# Privilege Escalation Through an Intermediary Service

A SaaS application has a `portal-api` service serving regular users and a `reporting-admin` service permitted to read reporting data across all tenants for reconciliation. Both services communicate over an internal network, and `reporting-admin` accepts only requests carrying a `portal-api` token.

A developer adds a "rebuild report" feature to `portal-api`:

```ts
// Intentionally insecure: high-privilege service accepts scope from caller.
app.post("/reports/rebuild", requireLogin, async (req, res) => {
  await reportingAdmin.rebuild({
    tenantId: req.body.tenantId,
    includeAllTenants: req.body.includeAllTenants
  });
  res.sendStatus(202);
});
```

A user in tenant A sends `includeAllTenants: true`. `portal-api` authenticates as a valid service, so `reporting-admin` complies and reads system-wide data. The user does not hold admin permissions directly; they **go through a service permitted to call a privileged service to achieve an effect they are unauthorized to perform**.

This is a form of **privilege escalation through an intermediary service**, typically tied to **confused deputy**: a privileged component is induced to act on behalf of a principal lacking sufficient authority.

In the **Hierarchical trust** chapter of the *Secure Design Principles* module, the objective is to structure trust layers and service call chains so that **a less-trusted party's privileges are never automatically elevated to those of a more-privileged party**. We apply **least privilege, secure defaults, defense in depth, and fail-secure error handling**, identify **trust boundaries**, reduce attack surface, and evaluate architectural decisions before deployment.

> **Central question:** when service A calls service B using A's technical identity, **whom is B actually serving, what action is it executing, on which resource, and what authority justifies B exercising its own privileges?**

## 1. Hierarchical Trust Does Not Mean "Inner Services Are Always More Trusted"

A system often has multiple layers or levels of trust:

- Browser users or external clients.
- API Gateway or BFF serving a group of users.
- Application services with business read/write data access.
- Workers, operations services, or reconciliation systems with broader technical privileges.
- IAM, KMS, database, deployment infrastructure, and audit administration systems.

We can picture these as a **trust hierarchy**, yet this is **not an absolute ordering** where every "upper" party unconditionally trusts every "lower" party.

A payment service authorized to send payment instructions does not necessarily have permission to view HR records. An operations service authorized to deploy applications does not automatically gain permission to view every account's contents. Two roles may be **incomparable** on a simple high–low axis.

Therefore:

1. **Purpose-specific trust:** trusting a service to authenticate requests does not mean trusting it to approve refunds.
2. **Data-source trust:** information from an authoritative data store differs from client-supplied headers.
3. **Action/resource trust:** permissions on tenant A do not imply permissions on tenant B.
4. **Temporal trust:** permissions granted when creating a job may no longer hold when the worker executes.
5. **Environment trust:** a staging identity cannot automatically be used in production.

### Concepts to Distinguish

| Concept | Question It Answers | Example |
| --- | --- | --- |
| **Authentication** | Which user or workload is calling? | mTLS verifies `portal-api` |
| **Authorization** | Does the principal have permission to run action on this resource? | User A holds `report.export` on a tenant A report |
| **Delegation** | Who grants permission to perform **part** of the work for whom, within what scope? | Token delegating read access to report R for 10 minutes |
| **Impersonation** | Is one party permitted to act as another via an approved mechanism? | Support access bound to a ticket and audit trail |
| **Privilege escalation** | Did effective privileges exercised exceed granted authority? | Regular user triggers an all-tenant export job |
| **Confused deputy** | Was a privileged component misused to run unauthorized tasks? | Admin worker trusts `isAdmin` inside user payload |
| **Trust boundary** | Where do data/privileges cross control domains? | HTTP client → API; API → privileged worker |

**Authenticating A as A does not mean A is authorized to ask B to run every function B is capable of.**

## 2. Mechanism of Privilege Escalation Through an Intermediary Service

An attack path commonly has five logical steps:

1. **Low-privilege attacker** — a valid user, tenant A, or low-privilege workload.
2. Attacker **feeds input into an intermediary service** via API, queue, webhook, file, or configuration.
3. Intermediary service **holds credentials or reachability to call a privileged service**.
4. Target service **confuses the intermediary service's identity with the end requester's authority**, or trusts manipulated parameters.
5. A sensitive action executes under higher privilege than actually granted to the user.

```mermaid
flowchart LR
    U[Tenant A user - low privilege] -->|tenantId B or allTenants| A[Portal API]
    A -->|Valid service token| B[Reporting Admin]
    B -->|Broad DB credential| D[(All-tenant data)]
    B --> O[Export file]
    O -. Out-of-scope data .-> U
```

The flaw need not involve a forged service token. The token can be completely valid. Failure occurs because **the target service accepts requests exceeding the caller's business scope** or **equates the executor's technical privileges with the requester's rights**.

### Three Privileges That Must Stay Separate

For a request passing through A to B, distinguish:

- **End-user authority:** what permissions does the end user hold under policy?
- **Caller/workload authority:** which APIs on B is A allowed to invoke?
- **Executor capability:** which resources can B access to complete the work?

An action is valid only if **all relevant conditions** hold. Never infer that the user gets all of B's capabilities merely because A can connect to B.

## 3. Confused Deputy and "Borrowing" a Service's Privileges

A **deputy** is a component entrusted to perform work using capabilities the requesting principal does not hold directly. This is a normal pattern: the frontend has no database keys, yet the API can read data **on the user's behalf**.

It becomes a **confused deputy** when the deputy applies its privileges to a target requested by the caller **without accurately checking the caller's authority over that target**.

### Example 1 — Cross-Tenant Data Export

A tenant A user calls an aggregation endpoint sending `tenantId=tenant_B`. The intermediary service holds a SQL credential reading all tenants and returns B's report.

### Example 2 — Elevated Rights via Job Queue

A worker holds permission to delete across all of object storage. Users may request deletion of their own file, yet can pass any `bucketName` or `prefix`. The worker applies its powerful credential and deletes out of scope.

### Example 3 — HTTP Proxy With Privileged Token

An internal endpoint accepts a `path` from the caller and forwards it to Admin API with a service token. A user can choose `/users/grant-role` even though the UI intended `/reports/summary`.

### Example 4 — CI/CD and Control Plane

A service only allowed to request builds can pass arbitrary service account names or deployment targets to a pipeline permitted to deploy production. If the pipeline trusts the request, it can attach privileged credentials or modify out-of-scope applications.

### Example 5 — Customer Support System

A support tool has privileges to open details by ticket. If a regular user can pick `ticketId` and `targetUserId` and the tool fails to check the relationship, the support service can view someone else's profile using its privileges.

**Common thread:** a privileged capability may be legitimate and necessary, yet **request provenance and the scope within which that capability is exercised** must be independently controlled.

## 4. "Internal Trusted" Is Insufficient as a Privilege Policy

An anti-pattern:

```ts
// Intentionally wrong: caller-set x-internal flag.
app.post("/internal/grant-role", async (req, res) => {
  if (req.headers["x-internal"] === "true") {
    await roles.grant(req.body.userId, req.body.role);
    return res.sendStatus(204);
  }
  return res.sendStatus(403);
});
```

Even if the service has no public Internet route, an attacker can exploit a compromised workload, an SSRF endpoint, a queue, or an internal account to send the request.

These signals **do not automatically prove business authorization**:

- Request coming from a private subnet, VPC, VPN, or cluster.
- An `X-Internal`, `X-Role`, or `X-Tenant` header carrying an expected value.
- A token signed for service A without specific permissions.
- A successful mTLS connection with a valid workload.
- An endpoint documented only in internal docs.
- A message signed by a producer, when the producer lacks permission for that action/resource.

**Service authentication** proves workload identity at a given boundary; **service authorization** decides which capabilities the workload may invoke; **end-user authorization** or **delegation** decides on whose behalf and on which resources.

## 5. Threat Model for a Multi-Hop Call Path

Consider the path:

```text
User -> API Gateway -> Portal API -> Reporting Service
      -> Export Worker -> Data Store -> Object Storage -> Download API
```

At **each hop**, document:

| Hop | Verified Identity | Untrusted Data/Attributes | Privilege That Must Be Enforced |
| --- | --- | --- | --- |
| User → Gateway | User session/access token | `tenantId`, `resourceId`, `allTenants` | Endpoint access and request rate limits |
| Gateway → Portal | Gateway–service identity/channel protection | External identity headers, mixed context | Reject spoofed user headers |
| Portal → Reporting | Portal service identity and user/delegation context | Client-asserted scope/role | Which operations Portal may call; which resources user may act on |
| Reporting → Queue | Producer identity and job record | Payload with permission flags, self-asserted tenant | Only jobs with valid scope and provenance |
| Queue → Worker | Worker identity, verified job origin | Forged messages, stale/replayed jobs | Execution-time authority per chosen model |
| Worker → DB | DB role/workload identity | Queries, object IDs, tenant context | Data within job scope; DB least privilege |
| Worker → Storage | Worker identity and bucket policy | Object key, destination, file sharing | No public writes or writes outside prefix/tenant |
| Download API → User | File-downloading principal | Job ID, signed URL | Permission on export **result** and token lifecycle |

This is illustrative: not every system needs user JWTs, mTLS, and a delegation token simultaneously at every hop. **Specify clearly what is trusted, which evidence crosses, who verifies it, and to what scope.**

### Two Attack Paths Always to Diagram

1. **Data plane:** user → request → service → database, storage, payment, email.
2. **Control plane:** low-privilege user or service → rights to alter jobs/roles/deployments/policies → ability to use privileged services.

If A cannot call the database directly yet can change B's role or launch a Pod using B's identity, the boundary can still be crossed.

## 6. Authorization at Decision Points and Enforcement Points

A system may use:

- **Policy Decision Point (PDP):** component returning `ALLOW/DENY/INDETERMINATE` based on principal, action, resource, and context.
- **Policy Enforcement Point (PEP):** component blocking the action unless a valid decision exists.
- **Policy Information Point (PIP)** or attribute source: user memberships, ownership, object state, approvals, tenants.

A multi-service request may call a shared policy engine for consistency. Yet **the target service must have an enforceable boundary**; never merely trust that the caller already checked when requests can arrive via other paths.

```mermaid
flowchart TD
    A[Portal API: verifies user] --> B[Privileged Service PEP]
    B --> P{PDP: caller + user + action + object + context}
    P -->|ALLOW| D[Domain use case]
    P -->|DENY / indeterminate| N[Reject, no side effects]
    D --> DB[(Least-privilege DB)]
    Q[Worker entrypoint with own identity] --> B
```

The diagram illustrates **invariant logic**: if the worker does not call the same PEP per contract, it must enforce equivalent policy before acting. Not every worker must call B over HTTP, yet no broad-privilege direct data-write path skipping policy may exist.

### A Composable Authorization Check Model

```text
ALLOW executor B to run action X on resource R if:

  authentication(B's immediate caller) is valid
  AND caller is permitted to request X on this resource type
  AND end-user or delegated principal has permission X on R
  AND R belongs to verified tenant/scope
  AND business/approval conditions remain valid
  AND B is permitted to use technical capability for that exact task
  AND no mandatory policy forbids the action

When any required condition is missing: DENY or do not execute.
```

There exist **system-owned tasks** without a direct end user. In those cases, the business principal is an **explicitly authorized workload/system job**, rather than filling the gap with a fake "admin" user.

## 7. End-to-End Example: Portal → Reporting Admin

Suppose a sales platform has:

- `portal-api` serving regular users.
- `reporting-service` generating per-tenant reports, holding technical privilege to query multiple tenants.
- `reporting-admin` generating system-wide reports under a dedicated compliance process.
- `report-export-worker` writing files to object storage.
- `tenant_A` and `tenant_B` holding distinct customer data.

### Security Invariants

**Invariant A:** tenant A users cannot export B's data via any route, queue, or worker.

**Invariant B:** system-wide reports are created only with a principal/delegation matching the privileged function, scope, approval, and policy lifetime.

**Invariant C:** a compromised user-plane service cannot forge tokens, messages, jobs, or alter policies to execute privileged exports.

**Invariant D:** exported files can be downloaded only per appropriate authorization; valid job issuance does not make the file public.

### Anti-Pattern: "Proxy" to Admin Service

```ts
// WRONG: caller controls privileged functionality.
app.post("/reports/run", requireLogin, async (req, res) => {
  const response = await adminClient.post(req.body.adminPath, {
    tenantId: req.body.tenantId,
    report: req.body.report
  });
  return res.json(response);
});
```

Here the API authenticated the user, yet `adminPath` can target functionality outside the user's permissions. `adminClient` uses the service's powerful credential to send commands. Thus the API becomes a **privileged proxy**.

Another dangerous variant keeps a fixed path while forwarding `runAsAdmin: true`, `ignoreTenant: true`, or `requestedRole: "root"` from the client.

### Alternative Design: Separate Capabilities and Scoped Contracts

The user API needs no knowledge of the admin service's system-wide functions. It calls only a business-meaningful operation **constrained right at the contract**:

```ts
type TenantReportRequest = {
  reportIds: ReadonlyArray<string>;
  fields: ReadonlyArray<"number" | "date" | "total">;
};

type VerifiedContext = {
  user: VerifiedPrincipal;
  tenantId: string; // Membership verified server-side
};

async function requestTenantReport(
  context: VerifiedContext,
  input: TenantReportRequest
) {
  const scope = await reportPolicy.authorizeAndBuildScope({
    actor: context.user,
    action: "report.export.tenant",
    tenantId: context.tenantId,
    reportIds: input.reportIds,
    fields: input.fields
  });
  if (!scope) throw new AccessDenied();

  return tenantReportingClient.requestExport({
    requestedBy: context.user.id,
    authorizationRef: scope.ref,
    tenantScope: scope.tenantId,
    reportIds: scope.reportIds,
    allowedFields: scope.fields
  });
}
```

**Important:** objects like `VerifiedContext` or `scope.ref` are purely illustrative. If callers can construct `VerifiedPrincipal` themselves or forge `scope.ref`, the system is still bypassed. An authoritative permission verification source and mechanism for issuing/checking grants or policy decisions are required.

### Target Service Must Enforce Authorization

```ts
// Pseudocode: target enforces policy itself rather than merely trusting caller.
async function createTenantExport(request, workloadIdentity) {
  assertVerifiedWorkload(workloadIdentity, "portal-api");

  const grant = await authorizationGrants.resolve(
    request.authorizationRef
  );
  if (!grant || grant.status !== "ACTIVE") {
    throw new AccessDenied();
  }

  if (grant.action !== "report.export.tenant" ||
      grant.tenantId !== request.tenantScope ||
      grant.requesterId !== request.requestedBy) {
    throw new AccessDenied();
  }

  if (!sameScopeOrNarrower(request.reportIds, grant.reportIds) ||
      !sameScopeOrNarrower(request.allowedFields, grant.fields) ||
      grant.expiresAt <= nowUtc()) {
    throw new AccessDenied();
  }

  const allowed = await policy.evaluate({
    caller: workloadIdentity,
    delegatedPrincipal: grant.requesterId,
    action: "report.export.tenant",
    resourceScope: request.reportIds,
    tenantId: grant.tenantId
  });
  if (allowed !== "ALLOW") throw new AccessDenied();

  return tenantExportJobs.createFromVerifiedGrant(grant, request);
}
```

In practice, consider **atomicity, anti-replay, and grant revocation**; prevent using expired `grant`s or reusing them under invalid conditions. If the workflow uses delegation tokens instead of grant records, verify **issuer, audience, scope, action, resource, expiry, and binding** per the chosen protocol.

The right design leaves **no convenient path for the user API to issue an "export all tenants" command**. Privileged exports should have a dedicated workflow and identity with sufficiently strong checks.

## 8. Delegation: Explicit and Bounded Authority

**Delegation** allows a service to execute part of a task **on behalf of** another principal. This is a legitimate need in multi-hop architectures.

For example, a user holds `document.read` on D1 and asks an OCR service to summarize D1. OCR needs permission to read D1, without needing all other user permissions or access to all documents.

Safe delegation specifies:

1. **Issuer:** who has authority to issue the delegation proof?
2. **Subject/delegator:** whose original authority does it stem from?
3. **Actor/delegatee:** which service is permitted to use the proof?
4. **Audience:** which target service accepts it?
5. **Action/scope:** what may be done, on which resource or resource set?
6. **Expiry and revocation:** until when is it usable, and how is it revoked?
7. **Binding:** is it bound to a request/job/tenant or key holding the token?
8. **Audit:** are both user and executing service traceable?

### The Concept of Attenuation (Narrowing Privilege)

Delegated privileges should **never exceed actually granted permissions**, and subsequent hops must receive only the appropriate scope:

```text
User has: document.read(D1), document.edit(D1), document.read(D2)
             |
             | Delegate to OCR service
             v
OCR receives: document.read(D1) for 5 minutes
             |
             | Delegate to parser worker (if needed)
             v
Parser receives: read content blob of D1 within job J

Lacks rights: document.edit, read(D2), grant roles, download other tenants' data.
```

The diagram depicts the **target design**, not that merely having a token automatically narrows rights. Tokens must be issued and services must verify them per the model.

### On-Behalf-Of (OBO) and Token Exchange

Protocols exist allowing a service to exchange an eligible token for one aimed at a downstream service with explicit scope/audience. When using them:

- Use solutions **supported by the identity provider** with clear security contracts.
- Never forward an access token issued for service A unchanged to B if the audience does not match.
- Never trust a caller-sent `onBehalfOf: userId` claim.
- Never allow token exchange to mint tokens stronger than the user's or caller's rights unless policy grants explicit special delegation.
- Never persist long-lived tokens in queues/logs for "convenience."
- Separate delegated user flows from service-owned tasks to avoid turning system credentials into user permissions.

**Note:** delegated user token models and service-to-service authorization models can work together rather than replacing one another. Target services typically must check **both immediate caller identity and delegated scope**.

## 9. Distinguishing Delegation From Impersonation and Break-Glass

In some environments, support or operations must access resources on a user's behalf. Poorly designed "impersonate" features can become organization-wide escalation paths.

A support workflow may require:

- Strongly authenticated support actor with appropriate permission.
- Valid ticket, explicit purpose, specific target account/tenant.
- Time- and action-bounded access; no default possession of all secrets or sensitive data.
- Independent approval where required for sensitive privileges.
- Recording **both the support identity and the represented identity**, never logging solely as the user.
- Labeling the support session, controlling termination/revocation.
- Never allowing low-privilege users or services to trigger `runAsSystem` or `impersonateAdmin` flags.

**Break-glass** is a managed emergency mechanism; it should never serve as a fallback whenever a service lacks rights. Separate daily paths from emergency paths with scope, expiration, monitoring, and post-review.

### Selection Matrix

| Purpose | How Authority Is Represented | What Must Be Protected |
| --- | --- | --- |
| Worker processing user job | Delegated principal or scoped grant | User/tenant/action/resource, execution-time validity |
| Policy-based data cleanup scheduler | System workload identity with dedicated permissions | Job type, data scope, schedule, and job-edit rights |
| Support assisting an account | Controlled impersonation or ticket-bound support | Real actor, purpose, audit, expiration |
| Emergency procedure | Break-glass/JIT access | Approval if feasible, TTL, monitoring, revocation |
| Service calling routine internal API | Service identity + operation authorization | Caller, endpoint/action, resource scope |

Never use one "superuser token" mechanism for all the above needs merely for implementation simplicity.

## 10. Per-Hop Authority: Source Identity Differs From Effective Authority

When A calls B, B typically observes **immediate caller = A**, rather than the end user. If B relies only on A's privileges, it may exceed the user's scope. If B relies only on a header user ID, attackers can spoof users.

### What a Request Context May Contain

```json
{
  "callerService": "portal-api",
  "delegation": {
    "issuer": "trusted-authorization-service",
    "subject": "user_12",
    "audience": "tenant-reporting-service",
    "tenant": "tenant_A",
    "action": "report.export.tenant",
    "resourceSetRef": "scope_441",
    "expiresAt": "2026-12-03T12:00:00Z"
  },
  "correlationId": "request_918"
}
```

This is a **conceptual structure**, not a signed JWT or verified evidence. The target service must verify source/caller, delegation issuer, and grant/token content; never trust JSON just because it carries an `issuer` field.

### Risk of Identity Laundering

**Identity laundering** occurs when a low-trust identity/role or request passes through a service and is subsequently **misinterpreted downstream as a more trustworthy request**.

Example:

```text
Client: X-User-Id: admin-1
    ↓
Gateway fails to strip header
    ↓
Portal forwards header unchanged
    ↓
Admin service trusts X-User-Id from portal
    ↓
Executes operation under admin-1 identity
```

Mitigations:

- Never trust client-set headers to authenticate identity.
- If using trusted proxy headers, gateway must strip/overwrite client headers and backend paths must be protected from out-of-contract callers.
- Target service verifies **protected identity context** using designed token/transport/contract mechanisms, not merely trusting header names.
- Never forward wrong-audience user tokens or blindly re-sign arbitrary user-asserted claims with a powerful service token.

## 11. Privileged Services Should Expose Intentional APIs, Not Generic Proxies

A privileged service may hold many capabilities: read, edit, delete, refund, grant roles, export data. If a low-privilege caller can call a generic endpoint like `POST /admin/execute` with arbitrary `action`, authorization becomes error-prone and prone to missed branches.

### Anti-Pattern

```ts
// Insecure if caller can pick arbitrary action/target.
await privilegedClient.execute({
  action: req.body.action,
  targetResource: req.body.targetResource,
  parameters: req.body.parameters
});
```

Better APIs provide semantic operations:

- `requestTenantReport(tenantId, reportIds)`
- `requestRefund(paymentId, reasonCode)`
- `rotateServiceCredential(serviceId, approvalRef)`
- `grantProjectMember(projectId, userId, role)`

Each operation defines its own contract for:

1. Authorized caller services.
2. Authorized principal/approval.
3. Supported resource and action set.
4. Domain conditions.
5. Quotas, retries, and idempotency.
6. Audit and outputs.
7. Handling when authorization cannot be verified.

Do not simply rename `execute` to `safeExecute` while still allowing callers to pick admin mode via self-asserted parameters.

### Command Injection as an Escalation Path

If a privileged service accepts shell commands, SQL, or URLs from a low-privilege caller and runs them with high privileges, that is **abuse of delegated functionality**. In design, replace arbitrary expressions with **allowlisted operations, schema-validated parameters, per-object permissions, and constrained credentials**; avoid exposing a general execution tool when the business case requires only a specific action.

## 12. Object-Level Authorization Must Follow Business Authority

A service technically permitted to read all tenants may need a broad credential for special duties. Yet when serving user A's request:

```text
ALLOW if:
  caller service is valid
  AND user A has permission X on object R
  AND object R belongs to permitted tenant or has explicit grant
  AND request falls within delegated scope
  AND business state permits action X
  AND no mandatory policy forbids
```

In multi-tenant systems, bugs often appear when code passes `tenantId` from the request body or path into a repository without verifying the user is authorized within that tenant.

### SQL Example: Constraining Queries by Scope

```sql
-- Tenant context must come from verified principal/grant.
SELECT id, tenant_id, total_amount, status
FROM invoices
WHERE id = $1
  AND tenant_id = $2;
```

Tenant-scoped queries reduce risk, yet **do not replace** business permissions like `invoice.read` or `invoice.export`. An actor in the same tenant may still be barred from reading a private invoice or exporting sensitive data.

### Row-Level Security (RLS) and Least DB Privilege

Where suitable, dedicated DB roles and RLS can limit the blast radius of application bugs. However:

- Never use superuser/`BYPASSRLS` for routine requests.
- Verify the actual role used by the connection pool.
- Never allow low-privilege actors to arbitrarily set tenant context.
- Understand table-owner exceptions and `FORCE ROW LEVEL SECURITY`.
- For genuinely cross-tenant privileged reports, create a **dedicated authoritative path** rather than granting the same broad credential to all user queries.

**No single control covers all paths:** network, service policy, application authorization, and data-layer permissions complement one another.

## 13. Async Delegation: Queues and Workers Are New Privilege Hops

Suppose `portal-api` checks permissions at 10:00 and creates a job. The worker runs at 10:30, after the user's role was revoked or the report moved to another tenant. The queue carries only `jobId` or a signed message.

**A created job does not mean every future action is permitted.**

Model:

- Who may create jobs, and on which topics/queues?
- Who may publish/replay; is the job store protected against scope tampering?
- Under what identity does the worker read jobs, and what are its DB/storage privileges?
- Is the job authorized via **recheck at execution** or **durable scoped grant**?
- If user/tenant/grant/object changes, how are queued jobs handled?
- Can retries and replays run a payment or export twice?
- Does a DLQ/admin console expose a "force execute" bypassing policy?
- Do output files have separate download/retention permissions?

### Example Trusted Job Record

```json
{
  "jobId": "exp_991",
  "jobType": "TENANT_REPORT_EXPORT",
  "requestedBy": "user_12",
  "tenantId": "tenant_A",
  "reportScope": ["report_A1", "report_A2"],
  "allowedFields": ["number", "total"],
  "authorizationMode": "RECHECK_AT_EXECUTION",
  "status": "PENDING",
  "expiresAt": "2026-12-03T12:00:00Z",
  "version": 1
}
```

Fields are **data verified and persisted by an authoritative API**, not raw client payloads. The worker must read the trusted job record, check state and scope, verify permissions per chosen policy, and only then execute side effects.

```mermaid
sequenceDiagram
    participant U as User
    participant A as Portal API
    participant J as Trusted Job Store
    participant Q as Queue
    participant W as Export Worker
    participant P as Authorization Policy
    participant D as Data/Storage
    U->>A: POST export report R
    A->>P: Authorize user + tenant + action + R
    P-->>A: ALLOW/DENY
    A->>J: Commit scoped job on ALLOW
    A->>Q: Enqueue jobId
    Q->>W: Deliver jobId
    W->>J: Claim and read valid job
    W->>P: Verify execution authority
    P-->>W: ALLOW/DENY/Unknown
    alt ALLOW
        W->>D: Scoped query and private output
        W->>J: Complete + audit
    else Denied or unknown
        W->>J: Reject or defer safely
    end
```

**Merely having had a request succeed at the API is not enough.** Queue and worker paths must preserve privilege invariants. If intentionally using durable grants, the worker checks grant scope, expiration, revocation status, and data-change conditions. Never assume every job must check the user's current role; document that choice explicitly in an ADR.

## 14. Preventing Replay and Privilege Confusion via Stale Messages

A message can be delivered multiple times due to retries, timeouts, or DLQ replay. If a worker holds high privilege and fails to verify job state, a sensitive operation can repeat or run after permissions expire.

Control layers must work together:

| Goal | Mechanism | Do Not Infer |
| --- | --- | --- |
| Reject forged jobs | Broker ACL + job store/trusted source + schema | Message existence equals permission |
| Prevent unintended duplicate runs | Atomic job claim, version, idempotency | Broker guarantees exactly-once for external systems |
| Reject expired authority | Expiry, revocation, policy recheck or contract grant | Old token/job stays valid forever |
| Preserve privilege level on retry | Retain job type/scope; no admin fallback | Retrying permission failure as admin is valid |
| Prevent tenant swap | Tenant bound from principal/grant and object metadata | `tenantId` in message is authority |
| Protect results | Private storage, download authz/TTL capability | API authenticated job creation means file is safe |

**Distinguish authorization from idempotency:** a job permitted to run once is not permitted to run unboundedly. Conversely, an idempotency key only prevents duplicates, without proving the request is authorized.

## 15. Credential Propagation: Do Not Escalate by Passing Tokens Arbitrarily

A token at service A may:

- Be issued for audience A, not B.
- Carry scope broader than the current business action.
- Carry A's service privileges without representing user permissions.
- Expire before the job runs.
- Be recorded in logs, messages, or traces.

Common anti-patterns:

1. **Forwarding wrong-audience tokens:** B trusts tokens meant strictly for A.
2. **Unconstrained token exchange:** exchanging a user token for an admin service token without checking user rights.
3. **Shared static API keys:** all services share one key calling all privileged functions.
4. **Service self-assertion:** A sends `userId=admin` or `scope=all` in JSON and B trusts it.
5. **Long-lived user tokens in queues:** hours later a worker uses a token no longer reflecting current rights or exposed in transit.
6. **Credential fallback:** when a token lacks permissions, code switches to system admin credentials.

### Token Management Principles

- Audience matches target service; never accept tokens solely on valid signature.
- Scope and resource fit the task; never expand rights along the delegation chain.
- Appropriate TTL, with rotation/revocation where needed.
- Never record secrets in URLs, logs, alerts, or unprotected job payloads.
- Target service verifies issuer, expiry, and token or grant contract.
- Use separate workload identities for user paths, workers, and privileged administration when risk profiles differ.
- If a bearer token leaks, anyone holding it can use it within validity bounds; consider sender-constrained tokens where ecosystem and risk warrant.

No token format replaces **authorization on the exact target object**.

## 16. Control-Plane Boundaries: Indirect Escalation Paths

Constraining API B is insufficient if A can alter B's policies or configuration:

```text
Low-privilege Portal service / CI
   → alters Deployment / IAM Role / ServiceAccount
   → runs workload with privileged identity
   → invokes database/admin operation
```

Privileges to review:

- Modifying IAM policies, trust relationships, or `AssumeRole`.
- Minting tokens or creating service accounts.
- Modifying Deployments/Pods, attaching secrets and privileged identities.
- Modifying NetworkPolicy, API Gateway routes, ingress.
- Adding producers to admin queues or modifying job stores/approval records.
- Modifying pipelines that sign artifacts, release, or deploy production.
- Reading another service's secrets, backups, or credential-bearing logs.

### Evaluate Effective Privileges Instead of Role Labels

A role named `viewer` might read high-tier secrets; a role `deploy-checkout` might alter `payments-admin`'s service account. Role names do not prove scope.

Designs should ensure:

- User plane cannot alter identities or policies of the privileged plane.
- CI/CD privileges are scoped per app/environment, separating untrusted code builds from deployment.
- Break-glass paths are granted with controls and audits, never used as permanent exceptions.
- Critical policy changes require owner, review, rollback, and verification.

## 17. Confused Deputy via URLs, Proxies, and External Resources

A service holding broad network reachability or credentials can be abused to call targets a low-privilege caller cannot reach. This risk arises in **proxy APIs, URL fetchers, import-from-URL, webhook callbacks, or dynamic connectors**.

### Privileged Proxy Example

```ts
// WRONG: attaching privileged token to caller-supplied URL.
async function forwardRequest(req) {
  return fetch(req.body.url, {
    headers: { Authorization: "Bearer " + privilegedToken }
  });
}
```

Risks: sending credentials to attacker-controlled endpoints, accessing out-of-contract internal networks, or calling unauthorized administrative routes.

### Design Approach

- Do not let callers pick arbitrary internal URLs/paths when the use case needs one specific API.
- Use server-side configuration for partner or target API origins.
- If dynamic callbacks are needed, isolate an HTTP client and workload identity lacking privileged credentials, restricting targets, schemes, ports, DNS/redirects, and egress.
- Expose allowlisted API operations with schema-validated parameters and action/resource authorization.
- Never attach admin tokens to requests targeting unverified URLs.
- Apply network egress policies to limit damage even if application validation fails.

**SSRF is a way of borrowing the deputy's connectivity**, which becomes privilege escalation if the deputy also holds credentials or network access the caller lacks.

## 18. Separating the User Plane and Privileged Plane

A single service can be guarded by strict policy, yet when privilege disparities are large, **separating execution planes** reduces risk.

### Before: One Shared Path With Too Many Privileges

```mermaid
flowchart LR
    USER[Tenant A User] --> API[Portal API]
    ADMIN[Admin] --> API
    API --> Q[Shared Queue]
    Q --> W[Worker using db_admin]
    W --> DB[(All tenants)]
    W --> S[(Shared Storage)]
```

### After: Privileges and Boundaries Separated by Work Type

```mermaid
flowchart LR
    USER[User] --> UA[Tenant Export API]
    UA --> UQ[Tenant export queue]
    UQ --> UW[Tenant-scoped worker]
    UW --> UD[(Tenant-scoped data)]
    UW --> US[(Private tenant output)]
    ADMIN[Authorized Admin] --> PA[Privileged API + approval]
    PA --> PQ[Privileged queue]
    PQ --> PW[Privileged worker]
    PW --> PD[(Approved broader scope)]
    PW --> PS[(Restricted output)]
```

Both paths can **share policy libraries, schemas, and infrastructure brokers** provided isolation is enforced via identities, ACLs, and data scopes. What must be minimized from sharing are **credentials, execution privileges, and state** across privilege tiers; two completely separate codebases are not strictly required.

### Note on "Separate Services"

Two Deployments with different names sharing the same `db_admin` and the same IAM role allowed to edit all policies **do not create a strong privilege boundary**. Process separation helps, yet inspect network, DB roles, secret stores, broker ACLs, storage, and control plane.

## 19. Designing Safe Privilege Execution When Errors Occur

**Fail securely** is critical when a multi-hop chain encounters timeouts or lost context.

| Error Event | Behavior to Protect | Anti-Pattern |
| --- | --- | --- |
| Cannot verify caller token | Do not call privileged operation | Trusting `X-Service` header |
| Missing delegation grant | Do not substitute system rights for user | Injecting `isAdmin=true` |
| PDP timeout | Do not execute authorization-gated action | `catch { return true }` |
| Job record missing/scope mismatch | Do not execute payload | Creating new job from message |
| User role revoked before execution | Follow chosen policy, never exceed granted bounds | Using admin credential for convenience |
| Resource transferred tenant | Re-evaluate scope and state | Continuing with stale metadata |
| DB query finds no object | Never drop tenant filter to "retry" | Unscoped `findById` |
| Object storage write fails after side effect | Reconcile, controlled retry | Writing public file to bypass |
| Privileged API lacks permission | Reject / route to approval workflow | Retrying via `/admin/force` |
| Audit service error | Act per policy and risk; avoid losing critical trace | Disabling audit permanently |

**Not every operational error must halt every feature.** A service can degrade gracefully, such as displaying already-authorized cached views when an external dependency is down. Yet **never open access, mint grants, or mark privileged actions successful when mandatory conditions remain unverified**.

## 20. TOCTOU: Checked Before Does Not Guarantee Valid Later

**Time-of-check to time-of-use (TOCTOU)** arises when permission or resource state changes between verification and execution.

Example:

1. `portal-api` checks that user has `report.export` on R at 10:00.
2. `reporting-service` accepts the request and enqueues it.
3. User's permission is revoked at 10:05, or R moves to tenant B.
4. Worker runs at 10:10 using a global read credential without rechecking.

This is not limited to two API calls. It also affects mutations:

- Someone authorized approves a DRAFT request, yet contents change after approval.
- A grant is checked before updating an owner, after which the owner changed.
- A job checks a quota upfront while concurrent calls hit the same transaction.

### Risk-Reduction Patterns

- Keep state checks and data writes inside a transaction or conditional update where possible.
- Use versioning/optimistic concurrency and bind side effects to the approved version.
- For long-running jobs, choose **recheck current policy** or **durable grant with scope and TTL** per business needs; do not pick one default blindly.
- Use idempotency keys for retryable operations.
- At irreversible points (payments, credential issuance, external data exports), verify conditions right before execution and reconcile.

### Conditional SQL Example

```sql
-- Illustrative: state and tenant must still match during UPDATE.
UPDATE report_jobs
SET status = 'RUNNING',
    version = version + 1
WHERE id = $1
  AND tenant_id = $2
  AND status = 'PENDING'
  AND version = $3
RETURNING id, tenant_id, version;
```

This query **does not verify whether the principal is authorized to export**. It only protects state consistency. Application/worker authorization and appropriate DB privileges are still needed.

## 21. Controlling Privilege Amplification

**Privilege amplification** occurs when a small permission turns into a much broader impact after passing through a service.

Examples:

- Permission to read one invoice turns into exporting all invoices because the service accepts an overly broad filter.
- Permission to initiate one refund turns into sending multiple refunds due to retries lacking idempotency.
- Permission to create a routine job turns into modifying the job's approval status.
- Permission to upload a file turns into writing into another service's config bucket.
- Permission to call one reporting API turns into running arbitrary SQL under an all-powerful account.

### Mitigations Against Amplification

1. **Operation specificity:** APIs expose defined operations, not arbitrary shell/SQL/paths.
2. **Scope binding:** tenant, resource IDs, fields, amounts, and recipients bound from trusted sources.
3. **Quotas:** object counts, job counts, partner call counts, export data volumes.
4. **Least-privileged identity:** services/workers hold no credentials broader than tasks require where feasible.
5. **Non-bypassability:** HTTP, gRPC, queue, CLI, and admin tools all preserve authorization conditions.
6. **Idempotency:** retries/replays do not multiply unintended side effects.
7. **Audit:** trace requester, intermediary, executor, and outcome.
8. **Defense in depth:** data layer and infrastructure also constrain scope.

Note: quotas only limit resource abuse; **they do not substitute for authorization**. Exporting even a single invoice of another tenant remains a security flaw.

## 22. Protecting Privileges Across Multi-Service Call Chains

With `A → B → C`, **authority creep** can happen: each hop adds privileges or drops who initiated the request.

### Gradual Permission Broadening Diagram

```text
Tenant A user:
  Holds read(report A1)

Service A:
  Allowed to call B/report.read

Service B:
  Holds service credential to call C/report.export-all

Service C:
  Holds DB read across all tenants

If C only checks "is B a valid service" → user A can influence
export capabilities far broader than original rights.
```

### Design Rules per Hop

- **A:** authenticate user, check action/resource, establish scoped delegation context.
- **B:** authenticate A; verify scope and call C only with matching operations/parameters.
- **C:** authenticate B; verify operation and scope from authoritative grant/context; enforce data policy.
- **Every hop:** do not widen scope, replace requester with a default admin service, or drop correlation/audit.
- **No user present:** must have explicit system-owned authorization, never using "no user" as an excuse to skip authorization.

In code reviews, watch out for phrases like:

- "B already checked permissions so C doesn't need to."
- "C only takes internal requests."
- "If `userId` is missing, run as system."
- "The worker has broad DB rights so let it handle it."
- "Service B's role is `admin`, so every request from B is valid."

These are signs to demand proof or a redesign.

## 23. Organizing Audits When Effective Principal and Executor Differ

A log stating `actor=reporting-admin-service` hides **which user initiated the work**. Conversely, logging only `actor=user_12` hides which service/credential actually executed it.

Consider recording:

| Audit Field | Meaning |
| --- | --- |
| `requesterPrincipal` | Originating user/workload initiating the operation |
| `immediateCaller` | Service directly invoking the PEP |
| `executorIdentity` | Workload executing the side effect |
| `delegationRef` or `approvalRef` | Delegation/approval provenance |
| `action`, `resourceScope`, `tenantId` | Action and affected resource set |
| `decision` and policy version | Why allowed/denied |
| `requestId`, `traceId`, `jobId` | Linking hops and async jobs |
| `outcome` and side-effect IDs | Actual side effects succeeded/failed/unknown |
| `timestamp`, environment | Temporal and environmental context |

Never log raw bearer tokens, private keys, or full personal data payloads unnecessarily. Audits must protect against edit/delete so a low-privilege service cannot erase its tracks after invoking a privileged path.

## 24. Threat Scenario Matrix: What Capabilities Might an Attacker Have?

When reviewing, do not merely ask "can outsiders call the admin API?" Test varying levels of attacker control:

| Assumed Capability | Escalation Path That Could Form | Must Prove |
| --- | --- | --- |
| Valid tenant A user edits request body | Forged `tenantId`/`allTenants` | User/resource policy at target service |
| User guesses tenant B resource ID | Missing object-level authorization | No out-of-scope object read/edit |
| User controls webhook/callback URL | Privileged SSRF/proxy | Egress, credential scoping, URL contract |
| Low-privilege service compromised | Calls admin API using service token | Service-to-service authorization, operation scope |
| Queue producer flawed/compromised | Job with `isAdmin=true` | Trusted job record, broker ACL, policy at worker |
| Old job replayed | Expired grant / duplicate side effects | Expiry, revocation, idempotency |
| CI runner compromised | Deploys workload with strong service account | Control-plane RBAC, separation of duties |
| A's token leaked | Token used for wrong audience/scopes | Token validation, credential lifecycle |
| Admin/service compromised | Out-of-duty impact | Least privilege, compartmentalization, monitoring |
| PDP or database fails | Fallback granting access | Fail securely, no side effects |

A useful threat model traces the **concrete path from initial privileges to assets**. Mitigations must sever edges in that graph.

## 25. Negative-Path Testing to Detect Escalation

A valid `POST /reports/export` test returning 202 does not prove the absence of privilege escalation. Test **privilege expansion across multiple hops**.

### Test Matrix

| Scenario | Expected Outcome |
| --- | --- |
| User A requests authorized tenant A report export | ALLOW with valid scope and fields |
| User A sends `tenantId=tenant_B` | DENY, no job created or B data exported |
| User A sends `includeAllTenants=true` | Does not enter privileged mode |
| User A alters `requestedBy=admin` | Does not alter verified principal |
| User A calls generic proxy endpoint picking `/admin/export-all` | Arbitrary API nonexistent or blocked by policy |
| Service A holds valid token yet calls out-of-scope action | Service B denies |
| Token with audience strictly for A forwarded to B | B rejects wrong-audience token |
| Queue message carries `isAdmin=true` without grant | Worker does not run privileged action |
| User permissions revoked before worker runs | Handled per recheck/approved grant policy, never exceeds scope |
| Grant valid for action yet wrong resource ID/tenant | Denied |
| Job replayed | Produces no duplicate side effects |
| Policy service timeout | Does not execute permission-gated action |
| DB scope query drops tenant filter | Data-layer permission/tests detect and block |
| Worker user reads admin worker's secret | Secret/IAM denies |
| User downloads another principal's export file | Returns neither data nor valid capability |
| Low-privilege service modifies IAM/Deployment of privileged service | Control plane denies |
| Audit traces job | Contains requester, caller, executor, and decision |
| Valid privileged export with sufficient approval | Executes exact scope, audited, file protected |
| Valid user flow after plane separation | Continues working without regression |

### Verify Side Effects Instead of Only Status Codes

An endpoint returning `403` after already enqueuing a system-wide job is still a failure. Tests must verify:

- Database contains no unauthorized changes.
- Queue contains no executable out-of-scope jobs.
- Object storage contains no files or links exposing wrong-tenant data.
- No refund or role-grant commands were dispatched without authorization.
- Audit shows request rejection at the actual enforcement point, not only in the UI.

### Given–When–Then

```gherkin
Scenario: User cannot borrow intermediary service's privileges
  Given user A belongs to tenant A and only holds report.export.tenant
  And reporting service holds technical capability to read multiple tenants
  When A sends a request to export tenant B reports via portal API
  Then reporting service creates no tenant B data export
  And no unauthorized files or jobs are created

Scenario: Valid service token does not substitute for user authorization
  Given portal-api is authenticated when calling reporting-service
  And request involves user U lacking permission on resource R
  When portal-api asks reporting-service to process R
  Then reporting-service denies the action outside U's permissions

Scenario: Wrong-audience token cannot be forwarded
  Given token T was issued to call service A
  When service B receives T as authorization evidence
  Then B rejects it if audience is invalid per contract
  And B executes no privileged task

Scenario: Job replay cannot outlive expired grant
  Given job J uses grant G scoped to tenant A
  And G expired before J is replayed
  When worker re-receives J
  Then worker does not execute export
  And does not switch to an admin service credential

Scenario: Workload control privileges stay within boundary
  Given CI principal may only deploy user-plane
  When CI attempts to alter privileged worker's service account
  Then control plane denies
  And privileged worker's identity remains unchanged

Scenario: Policy failure does not turn into admin privilege
  Given authorization service cannot verify delegated permission
  When intermediary service requests a sensitive action
  Then target service does not execute the action
  And error event is appropriately recorded
```

## 26. Evaluating Design With an ADR

An **Architecture Decision Record (ADR)** clarifies why the system chose a delegation model or isolated privileged service.

```text
Decision: Prevent escalation across Portal -> Reporting Service

Context:
  Portal serves multiple tenants.
  Reporting holds broad data rights for both tenant exports
  and privileged compliance exports.

Security invariant:
  Requests from the user-plane never expand user rights
  into system-wide exports or another tenant's data.

Threats:
  Confused deputy via flags/IDs, proxy APIs,
  wrong token audience, queue replay, shared worker admin,
  control-plane access, and public output.

Decision:
  - Portal authenticates users and exposes only tenant-scoped operations.
  - Authorization grants or OBO tokens must carry audience/scope/TTL.
  - Reporting service authenticates immediate caller and delegated authority.
  - Tenant exports and privileged exports use separate identities/queues/workflows.
  - Data queries, DB roles, and storage are restricted per task.
  - Workers verify jobs and policy at execution per chosen model.
  - Admin/support flows carry approval, audit, and expiration where needed.
  - Any policy error never becomes ALLOW.

Alternatives:
  A. Trust portal's service identity.
  B. One admin worker with an isAdmin payload branch.
  C. Scoped contracts + target enforcement + privileged isolation.

Chosen:
  C, because A/B let low-privilege callers borrow high-privilege executors.

Tradeoffs:
  Adds issuance/revocation and multiple policies/identities to operate.
  In return, reduces blast radius, bypasses, and identity confusion.

Acceptance:
  Wrong tenant/action/grant denied with no side effects;
  wrong-audience tokens and job replays do not execute;
  valid privileged paths require approval;
  legitimate user exports continue working.
```

The ADR must explicitly state the authorization model chosen — **recheck at execution time** or **scoped durable grant** — along with revocation, expiration, and resource state-change handling. Never leave design correctness dependent on word-of-mouth conventions.

## 27. Common Misconceptions

**"The calling service uses mTLS, so the target service should trust all its requests."** mTLS proves peer identity, without granting action/resource rights or end-user permissions.

**"Service B is an admin service, so it naturally has admin privileges for every request."** B's technical privileges are not a license to pass all that capability to callers.

**"Just hide the admin endpoint and privilege escalation is impossible."** Low-privilege parties can trigger it via proxies, queues, SSRF, or legitimate intermediary services. URL names do not replace authorization.

**"The user was checked at API A, so C needs no checks."** When B, workers, or batch paths exist, C may receive requests lacking proper scope. C needs enforcement or trusted delegation evidence per contract.

**"Just pass userId in a header so downstream knows who called."** Unauthenticated caller headers can be forged; a trust chain and identity context protection are needed.

**"A validly signed token works on any service."** Audience, issuer, expiry, and scope still require verification; tokens cannot be reused outside their issued target.

**"Delegation is just copying user roles into a service token."** Narrow action, audience, resource, and lifetime to avoid turning a broad role into stronger privileges.

**"The worker already has permission to read all tenants, so object authz is unnecessary."** Broad infrastructure rights do not replace business decisions based on requester and job scope.

**"Authority expired, so retry as admin to avoid dropping the job."** That is a fail-open or out-of-process escalation path; wait/reject/re-approve per contract.

**"Splitting into two services means we split privileges."** If sharing DB superusers, credentials/secrets, queues, and control-plane rights, the user plane can still cross into the privileged plane.

**"Audits only need to log which worker ran."** Must trace original principal, immediate caller, executor, action, grant, and outcome to spot who borrowed privileges.

**"Rate limiting is enough."** Rate limiting constrains frequency, yet never legitimizes a single unauthorized operation.

## 28. Scenario Exercises

### Scenario A — Admin Flag in Message

`portal-api` accepts body `{tenantId, isAdmin}` and sends it to the queue; worker uses DB superuser to export.

*Task:* identify trusted/untrusted fields, where confused deputy occurs, and propose job records, delegated scopes, and identity/queue separation.

*Hint:* worker must never interpret self-asserted `isAdmin` as organization-wide authority.

### Scenario B — Valid Service Token but User Lacks Permission

`inventory-api` authenticates via mTLS with `pricing-admin`. A regular user calls `inventory-api` to edit product prices belonging to another tenant. `pricing-admin` only checks `inventory-api`'s identity.

*Task:* design immediate caller and end-user/delegation checks; specify resource scope and trusted attributes.

### Scenario C — Token Exchange Widening Scope

A user holds an `orders.read` token. Service A exchanges that token for `orders.write.all` to call B because B only supports one broad scope.

*Task:* identify privilege amplification; propose redesigning API B/token delegation and preserving original permissions.

### Scenario D — Worker Runs After Revocation

User creates an export job at 10:00, has permissions revoked at 10:05, and worker runs at 10:20.

*Task:* compare recheck at execution and expiry-bounded durable grants; specify behavior on policy timeout and if the file was already written.

### Scenario E — CI Modifies Service Identity

Pipeline `frontend-deploy` lacks permission to call the payments DB, yet can alter the privileged worker's service account.

*Task:* explain the control-plane escalation path and propose RBAC/IAM, deploy workflows, and audits.

### Scenario F — Proxy to Admin API

An endpoint created to call `/admin/reports/summary` takes a client-chosen `path`; the proxy uses an admin token.

*Task:* identify generic privileged proxy risks; design fixed-operation endpoints, token restrictions, and egress controls.

### Scenario G — Support Impersonation

Support agents have permission to view a ticket on request, yet the tool allows entering any user ID and mints a day-long session as that user.

*Task:* redesign the identity chain, ticket binding, scope, TTL, audit, and operations barred from impersonation.

### Scenario H — Signed Export URL

Worker writes files for the right tenant, yet the download link is issued to any user knowing `jobId`.

*Task:* analyze **output** privilege boundaries; choose authenticated download or scoped/TTL capability URLs, addressing revocation and logs.

### Scenario I — Payment Retries

A payment worker holds a broad partner token; on timeout, it resends the request with a new idempotency key and can double-charge.

*Task:* distinguish **authority to create a request** from **authority to repeat an action**; design attempt states and reconciliation.

## 29. Review Checklist for Escalation Through Intermediary Services

1. Identified **originating user, immediate caller, executing service, and resource owner** for every sensitive action?
2. Does any service/worker hold technical privileges broader than the requesting user's permissions?
3. Does the target service distinguish workload authentication from end-user/delegated authorization?
4. Does each hop clearly define **principal, action, resource, context, audience, and scope**?
5. Can roles, tenants, owners, or approvals be spoofed via self-asserted headers/bodies/messages?
6. Are tokens or grants verified for issuer, audience, expiry, action, resource, and revocation status?
7. Does any token exchange broaden permissions beyond user/caller scope without special delegation authority?
8. Are any generic `execute`/`proxy`/`runAsAdmin` endpoints exposed to low-privilege callers?
9. Does target service or worker enforcement prevent bypass across HTTP, gRPC, queues, CLIs, DLQs, or admin tools?
10. Are queries and storage bound to exact tenant/object/field, even when DB credentials are broad?
11. Do queues enforce producer/consumer controls, job scope, anti-replay, and execution-time authority?
12. When grants expire, users are revoked, or resources switch tenants, which authorization model applies?
13. Are authorization decision caches keyed by caller, user, action, object, tenant, policy version, and expiration?
14. Are credentials separated across workloads, environments, and privileged functions?
15. Can a compromised low-privilege service read secrets or alter identity/Deployment/IAM of a privileged service?
16. Do proxy, URL, callback, and egress paths prevent abusing services to reach out-of-contract targets?
17. When authorization cannot be verified, does the system **avoid falling back to admin identities**?
18. Do quotas, idempotency, versions, and state machines prevent a small request from amplifying into multiple side effects?
19. Do export files, download links, caches, buckets, and copies enforce independent rights matching the requester?
20. Do audits record **requester, caller, executor, delegated grant, decision, action, resource, and outcome** without leaking secrets?
21. Are there tests for user A requesting object B, wrong-audience tokens, forged messages, job replays, policy timeouts, and control-plane escalation?
22. Do denial tests verify **no unauthorized jobs/files/transactions/grants were created**?
23. Are valid paths and recovery workflows tested so security controls do not break business operations?
24. Has the ADR documented the **delegation model, trust assumptions, threat paths, tradeoffs, controls, and residual risks**?

## Key Takeaways

- **Hierarchical trust** does not mean "inner-layer" services are trusted for every request. Trust must bind to **identity, purpose, action, resource, timing, and attribute provenance**.
- **Confused deputy** occurs when a privileged service exercises its capabilities to serve actions beyond the requester's authority.
- **Service authentication ≠ user authorization:** targets must check immediate caller rights and delegated authority/context where business rules require.
- **Delegation should attenuate privilege:** audience, action, resource, tenant, lifetime, and revocation; never pass tokens arbitrarily or self-elevate roles.
- **No bypass via async/control plane:** queues, workers, DLQs, CI/CD, IAM, DB, and storage are new paths requiring protection.
- **Fail securely:** missing or unverifiable authorization produces no side effects; never use admin credentials as a fallback.
- **Verify via negative tests and audits**, measuring blast radius when a low-privilege user/workload is compromised.

When reviewing a multi-service diagram, ask: **"If a low-privilege user controls all inputs they can send to service A, can they induce service B or a high-privilege worker to act on assets outside the user's scope? If not, which boundary proves it?"** The answer must be **privilege contracts, enforcement points, and concrete tests**, never "B only accepts requests from internal services."
