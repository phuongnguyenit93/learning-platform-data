# Evaluating Designs via Public Interfaces Under Open Design

A system may conceal its source code, administrative paths, or database schemas, yet must still answer a fundamental question: **if someone knows how to invoke its public interface, can they bypass permissions or extract unauthorized data?** Secure designs must never rest on the assumption that attackers do not know how the system works.

**Open Design** states that **a mechanism's security should not depend on keeping the design or algorithm itself secret**. This aligns with the spirit of Kerckhoffs's principle in cryptography: systems must stay secure even when adversaries know how they operate, provided **genuine secrets** (like cryptographic keys and credentials) remain protected.

In the **Secure Design Principles** module, **"Evaluating designs via public interfaces"** focuses on inspecting contracts and observable behavior at **trust boundaries**: APIs, protocols, callbacks, webhooks, user-facing admin interfaces, file-download links, service-accessed queues, or SDKs. It applies **least privilege, secure defaults, defense in depth, and fail-secure error handling**, while shrinking attack surface and generating architectural evidence prior to deployment.

**Learning objective:** describe assets and actors through public interfaces; articulate security invariants that hold even when the design is known; analyze authentication, authorization, inputs/outputs, states, and errors; build external test suites; and distinguish the limits of public-interface review versus internal implementation checks.

## 1. Open Design Does Not Mean "Everything Must Be Public"

"Public interface" carries at least two easily confused meanings:

1. **An interface observable or documented for consumers:** request/response contracts, input schemas, token formats, states, and error behaviors. Even an **internal** service interface must be evaluated this way because internal clients can contain bugs or be compromised.
2. **An interface reachable from the public Internet:** public APIs, web pages, upload portals, or webhook endpoints. Its exposure level is an independent factor in attack-surface analysis.

Hence **public interface does not mean every endpoint is open to everyone**. An API can be clearly documented while still enforcing authentication, authorization, rate limits, and network access restrictions.

### What Can Be Public vs. What Must Be Protected

| Component | Principle | Explanation |
| --- | --- | --- |
| Authorization rules | May be described and evaluated | Stating that only subjects with `invoice.read` on the resource can view an invoice does not weaken protection |
| Request/response schemas and error states | Should have explicit contracts | Lets clients and reviewers detect ambiguity and test denied branches |
| Standard cryptography | Do not rely on algorithm secrecy | Keys and key management stay secret, not algorithm names |
| Signing keys, private keys, passwords, active tokens | **Never publish** | Secrets requiring dedicated governance and access controls |
| Personal info, customer records, sensitive internal content | **Never expose without authorization** | Open Design never replaces data security and privacy |
| Detailed infra maps, admin paths, internal configs | Share on need-to-know basis | Need not broadcast publicly for Open Design, yet secrecy must never be the sole safeguard |
| Security reviews and unpatched vulnerabilities | Share via coordinated processes | Experts can inspect while restricting live data and exploit details |

**Core point:** separate **mechanism secrecy** from **the secrets a mechanism protects**. An unpredictable URL can serve as a *bearer capability* when generated with high entropy, strict scope, and expiration; a fixed path merely "hidden" in frontend code is no substitute for permission checks.

## 2. Why Interface-Level Evaluation Matters

When reviewing a public interface, evaluators ask questions without needing every internal detail: **who can submit which actions, what data comes back, and which state transitions occur?** This forces architectures to express security guarantees as **observable or verifiable behavior**, rather than relying on vague claims like "the backend handles security."

Key benefits:

- **Exposes obscurity dependencies:** if swapping IDs, guessing routes, or knowing parameter names bypasses permissions, the design relies too heavily on obscurity.
- **Clarifies trust boundaries:** client inputs cannot turn into roles, tenants, owners, or allow decisions merely because the contract includes those fields.
- **Enables independent testing:** contract tests and negative tests can be derived directly from permission matrices and schemas without relying on the code author.
- **Reduces client/server divergence:** locks down one clear interpretation of states, errors, versions, and returned fields so clients never guess.
- **Establishes a baseline for change review:** when adding an endpoint, scope, or file-download method, teams can check whether existing invariants still hold.

Still, **observable interface behavior does not reveal all internals**. Black-box tests from the public interface catch flaws yet cannot prove every code path, infrastructure permission, or race condition is safe. Follow contract review with code, config, policy, and operational-evidence checks scaled to risk.

## 3. Start with an Asset, Actor, and Trust-Boundary Map

Example multi-tenant invoicing system:

- **Assets:** invoice contents, customer data, exported files, session tokens, invoice creation and approval authority.
- **Actors:** unauthenticated callers, tenant A users, tenant B users, tenant admins, export workers, external integration partners.
- **Interfaces:** invoice read API, export-job creation API, status API, file-download API, payment-status webhooks, and admin portal.
- **Invariants:** tenant A users receive zero tenant B invoice data; only authorized actors create jobs; download authority is verified independently of knowing the job ID.

```mermaid
flowchart TD
    EXT["Client / partner<br/>untrusted input"] --> EDGE["Gateway / API boundary"]
    EDGE --> AUTHN["Verify identity"]
    EDGE --> API["Business API / policy enforcement"]
    API --> PDP["Evaluate permission by actor,<br/>action, resource, tenant"]
    API --> DB[("Invoice data<br/>tenant-scoped")]
    API --> QUEUE["Create export job"]
    QUEUE --> WORKER["Dedicated-identity worker<br/>verify job scope"]
    WORKER --> DB
    WORKER --> STORAGE[("Private file store")]
    API --> DOWNLOAD["Verify download permissions"]
    STORAGE --> DOWNLOAD
    DOWNLOAD --> EXT
```

On the diagram, **trust boundaries** arise where untrusted requests become authenticated business requests, where the API dispatches jobs to workers, where workers read data, and where files move from private storage to recipients. Each boundary must identify its **authorization decision source** and **enforcement mechanism**, not just library names.

### Interface and Security-Impact Table

| Interface | Who Controls Input? | Dangerous Action | Expected Controls |
| --- | --- | --- | --- |
| `GET /invoices/{id}` | Client picks ID | Unauthorized invoice read | AuthN, resource-level authZ, tenant constraint |
| `POST /invoices/{id}/exports` | Client picks ID and options | Duplicate sensitive data | Verify `invoice.export`, quotas, format limits |
| `GET /exports/{jobId}` | Client supplies job ID | Monitor or infer another user's status | Job ownership permissions and filtered metadata |
| `GET /exports/{jobId}/download` | Client knows job ID | Download another user's file | Check download rights at request time; never treat job ID as permission |
| `POST /webhooks/payment` | Partner sends payload | Alter payment status | Origin and integrity auth, replay protection, state transitions |
| `PATCH /admin/roles` | Privileged caller sends config | Escalate roles and alter policies | Bounded admin privileges, change controls, auditing |

If you cannot fill in **subject, permission, resource, and side effects** for a row, interface docs are not ready for security evaluation.

## 4. Turning Security Commitments into Interface Contracts

API reference docs listing only method, URL, and sample JSON **omit security conditions**. To be reviewable, contracts for sensitive actions should specify:

1. **Permitted actors:** identity type, session conditions, scopes, or business permissions.
2. **Resources and scope:** where resource IDs originate and how tenant/owner relationships are verified.
3. **Inputs:** types, bounds, allowed fields, rejected fields, canonicalization order.
4. **Outputs:** fields returned per permission, preventing exposure of sensitive fields or other tenants' data.
5. **State:** whether the action reads, enqueues work, or executes immediately, and what side effects may occur.
6. **Errors:** handling of missing auth, insufficient permissions, missing resources, policy outages, duplicates, and rate limits.
7. **Lifecycle:** expired rights, revocations, retries, download URLs, caches, and legacy API versions.
8. **Evidence:** tests proving behavior and backend states to check beyond HTTP status codes.

### Express Security Invariants in Testable Form

> **OD-01:** For every principal in tenant A, requests to read or export invoices belonging to tenant B must never return B's invoice data or produce downloadable artifacts.

> **OD-02:** Whenever permissions cannot be verified, no API or job may treat `Indeterminate` or a timeout as `Permit`.

> **OD-03:** Knowledge of IDs, routes, token structures, or algorithm internals creates no new permissions.

> **OD-04:** Export outputs are delivered only to valid principals under download policy at time of use; leaked job IDs or links must not widen access beyond design bounds.

> **OD-05:** Any error state during sensitive writes must never silently create unauthorized side effects; retries obey explicit idempotency rules.

These requirements **do not depend on whether source code is open**. From the public contract, reviewers can craft valid and invalid calls to collect evidence; internally, implementers can point to exact enforcement sites.

## 5. Public Contract Example: A Reviewable Invoice API

Suppose `GET /v1/invoices/{invoiceId}` returns invoice data. An OpenAPI-style specification presents **data, auth, outcomes, and primary errors** visible to callers:

```yaml
# Condensed example illustrating an OpenAPI 3.x contract fragment.
openapi: 3.0.3
info:
  title: Invoices API
  version: 1.0.0
paths:
  /v1/invoices/{invoiceId}:
    get:
      summary: View an invoice within granted scope
      description: >
        Caller must hold invoice.read on the specific invoice.
        Authorization checks verified identity, organization,
        resource, and active policy.
      security:
        - bearerAuth: []
      parameters:
        - name: invoiceId
          in: path
          required: true
          schema:
            type: string
            minLength: 1
            maxLength: 64
      responses:
        "200":
          description: Invoice data within allowed scope
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/InvoiceView"
        "400":
          description: Invalid ID
        "401":
          description: Missing or invalid authentication
        "404":
          description: Not found or existence cannot be disclosed
        "429":
          description: Rate limit exceeded
        "503":
          description: Required security checks unavailable
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    InvoiceView:
      type: object
      additionalProperties: false
      required: [id, status, amount]
      properties:
        id:
          type: string
        status:
          type: string
        amount:
          type: number
```

**What this contract makes reviewable:** routes and actions are explicitly named, clients need not supply `isAdmin` or `tenantId` to assert privileges, responses declare exact allowed fields, and error conditions are documented. Returning `404` for certain unauthorized resources can curb existence leaks so long as the policy stays consistent and internal audits log the actual denial reason.

**What OpenAPI does not guarantee by itself:** declaring `bearerAuth` states only that a bearer credential is expected—it **does not prove tokens are verified properly, does not enforce `invoice.read` per object, and does not eliminate BOLA/IDOR**. Schemas also cannot stop runtime serializers from attaching extra fields. Always verify against live implementations and contract tests.

### Distinguishing Error Status Semantics

| Situation | Typical Appropriate Response | Security Meaning |
| --- | --- | --- |
| Missing/invalid credentials | `401` with generic message | Do not treat caller as authenticated |
| Valid session lacking object rights | `403` or `404` per existence-hiding policy | Deliver no unauthorized content or metadata |
| Invalid input syntax/schema | `400` or contract-defined error | Never try alternate parsers or guess caller intent |
| Valid resource, disallowed state transition | `409` where appropriate | Block illegal state jumps |
| Request limit exceeded | `429` if rate limiting applies | Protects capacity, never replaces authorization |
| Required policy evaluation failed | `503` or appropriate error | Never allow simply because the PDP timed out |

HTTP status codes are **communication contracts**, not proof that data and side effects remained protected. Verify specifically whether identical policies apply across REST, RPC, batch, and file-download routes.

## 6. Evaluating Authentication and Authorization from the Outside

### 6.1. Authentication Is Not Authorization

**Authentication** answers *who is calling?*; **authorization** answers *which actions may this actor execute on which resources right now?*

Holding a valid token never implicitly allows reading every ID on an endpoint. Users A and B may both log in, yet A cannot use their token to fetch B's documents. Clear interfaces specify **per-resource permission conditions**, never merely "requires login."

### 6.2. Evaluation Cases to Probe

- **Unauthenticated:** call endpoints with syntactically valid requests lacking credentials.
- **Invalid or expired session:** system must not downgrade to a privileged guest or reuse stale auth caches.
- **Valid session, wrong resource:** swap IDs across two tenants; zero unauthorized data returned.
- **Same tenant, different roles:** object permissions may be narrower than tenant membership; never treat tenant match as sufficient.
- **Action swapping:** holding `invoice.read` must not confer `invoice.export`, `invoice.approve`, or `invoice.delete`.
- **Condition changes:** finalized invoices, unapproved requests, or ownership transfers alter eligibility.
- **Alternate access paths:** probe file-download APIs, worker jobs, webhooks, SDKs, and legacy versions.

### 6.3. Object-Level Authorization and IDOR/BOLA

**Insecure Direct Object Reference (IDOR)** / **Broken Object Level Authorization (BOLA)** arises when backends take client-supplied IDs and return records without checking object rights.

```ts
// Anti-pattern: knowing the ID suffices to read any invoice.
async function unsafeGetInvoice(invoiceId: string) {
  return db.invoices.findById(invoiceId);
}
```

A more reviewable implementation makes **trusted scope** and **business authorization** explicit:

```ts
// Framework-agnostic pseudocode.
async function getInvoice(request: Request, invoiceId: string) {
  const principal = await identity.requireVerifiedPrincipal(request);
  if (!principal) return response(401, { code: "AUTH_REQUIRED" });

  const invoice = await invoiceRepository.findWithinTenant({
    invoiceId,
    tenantId: principal.tenantId
  });
  if (!invoice) return response(404, { code: "NOT_FOUND" });

  let decision: "PERMIT" | "DENY" | "INDETERMINATE";
  try {
    decision = await policy.canReadInvoice(principal, invoice);
  } catch {
    return response(503, { code: "AUTHZ_UNAVAILABLE" });
  }
  if (decision === "INDETERMINATE") {
    return response(503, { code: "AUTHZ_UNAVAILABLE" });
  }
  if (decision !== "PERMIT") {
    return response(404, { code: "NOT_FOUND" });
  }

  return response(200, projectInvoiceFieldsFor(principal, invoice));
}
```

**Note:** you must still verify `principal.tenantId` comes from a trusted identity source, `findWithinTenant` genuinely constrains the query, `canReadInvoice` evaluates current permissions, `projectInvoiceFieldsFor` omits sensitive internals, and sibling routes enforce matching guards. If two layers both trust a client-supplied tenant ID, they provide zero independent defense.

### 6.4. Questions Every Known Protocol Must Answer

1. If clients know **every endpoint name and ID structure**, which checks still block them?
2. If clients craft requests manually instead of clicking UI buttons, does the backend enforce permissions?
3. If clients tamper with `userId`, `tenantId`, `role`, `ownerId`, or `approved` in the body, where does the server get its decision?
4. When a user holds multiple sessions or one session is revoked, what policy governs?
5. If an object exists without caller permission, do responses, logs, or related fields leak existence or contents?

If any answer relies on "attackers don't know that field name" or "nobody sees this button," the design leans on obscurity rather than robust controls.

## 7. Evaluating Inputs, State, and Outputs

### 7.1. Input Contracts

Public interfaces receive **bytes wholly controlled by untrusted callers**. Documenting "this field is a `number`" is insufficient: specify concrete types, ranges, lengths, encodings, array counts, duplicate JSON keys, timestamp formats, canonicalization rules, and unknown-field handling.

Before supporting XML, YAML, ZIP, or custom parsers, verify whether business needs require those formats. More formats and "try another parser on error" fallbacks make proving consistent interpretation across layers much harder.

### 7.2. Output Contracts

For `GET /invoices/{id}`, verify:

- Does it return internal metadata like staff emails, service keys, or cross-tenant IDs, or only needed fields?
- Does it serialize raw ORM entities directly to JSON, risking accidental leaks when columns are added later?
- Do errors leak stack traces, DB queries, file paths, secrets, or customer data?
- Could cache/CDN headers accidentally serve private data across users?
- Do listings, search results, total counts, and metadata disclose resources the actor may not view?

Explicit **response projections** or allowlisted DTOs are far easier to audit than blindly serializing internal models carrying sensitive fields.

### 7.3. States and Transitions

A `POST /approve` route alone does not prove transactions enforce approval rules. Interfaces should specify states and legal transitions:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: Creator submits
    SUBMITTED --> APPROVED: Valid approver approves
    SUBMITTED --> REJECTED: Approver rejects
    APPROVED --> EXECUTING: Worker verifies permission
    EXECUTING --> EXECUTED: Execution source confirms
    EXECUTING --> FAILED: Unable to complete
```

For sensitive mutations, check whether **creators can self-approve**, whether approved content revisions are locked prior to execution, and whether concurrent requests can create illegal states. Interfaces describe states, yet real enforcement depends on **DB transactions, version checks, and write privileges** in the backend.

## 8. When a Public Interface Triggers Asynchronous Jobs

Suppose `POST /invoices/{id}/exports` returns `202 Accepted` with a `jobId`. Accepting a request **does not mean the file was safely generated**. A worker may execute minutes later after user rights or resource contents changed.

```mermaid
sequenceDiagram
    actor U as User
    participant A as API
    participant P as Authorization
    participant Q as Queue
    participant W as Worker
    participant S as Private storage
    U->>A: POST /invoices/42/exports
    A->>P: Check invoice.export on 42
    P-->>A: Valid Permit
    A->>Q: Job with actor, tenant, resource, scope
    A-->>U: 202 + jobId
    Q->>W: Job ready for execution
    W->>P: Verify job/permissions per policy
    P-->>W: Permit or deny/defer
    W->>S: Write file in private store if valid
    U->>A: GET /exports/jobId/download
    A->>P: Check current download rights
    P-->>A: Permit or deny
    A-->>U: File or fail-secure error
```

**Interface review checklist:**

1. Can users check **another user's job status** simply by knowing its ID?
2. Is `jobId` an intentionally protected *capability* or purely a lookup ID? If only an ID, **knowing it grants zero authority**.
3. What enters the queue payload? Does the worker trust client-supplied `tenantId`, `approved`, or `role`?
4. When rights are revoked before execution or download, which policy applies? Document and test this behavior explicitly.
5. If the worker writes the file but fails to update job status, could the file leak or become publicly reachable?
6. Could retries export data twice or email links to outdated recipients?

This demonstrates why **reviewing a single endpoint in isolation is inadequate**. Trace the entire chain from request initiation to **side-effect delivery**, since download or read routes frequently bypass initiation guards.

### Public Interfaces and Capability URLs

A signed download URL or strong random token with tight scope and lifetime can serve as a **bearer capability**: whoever possesses it performs one bounded action without another login step. That is a **deliberate permission model**, not inherently wrong.

Even so, the design must specify:

- Who may **issue** the URL and for which objects?
- Does the URL grant **read, write, delete, or downloading one specific object**?
- How are expiration, revocation, and reuse rules defined?
- Can the URL leak via logs, referrers, analytics, forwarded emails, or browser history?
- Once a recipient loses authorization, how long does an active URL remain usable, and is that risk accepted?

**Key distinction:** a high-entropy, properly signed and validated URL can be a real authorization capability; a guessed/hidden path like `/downloads/invoice-000042.pdf` is never a secure access mechanism. Open Design requires that the mechanism remain sound even when **how URLs are constructed is known**.

## 9. Webhooks and Integration Interfaces: Knowing Format Never Grants Rights

Webhooks must typically accept calls from external systems, often over the public Internet. If anyone knowing the JSON schema and webhook path can send `{"status":"PAID"}`, the system trusts **message formatting** rather than **origin identity and data integrity**.

A reviewable design clearly specifies:

- **Origin verification:** e.g., MAC or digital signatures per partner contract, with securely managed and rotated keys/certificates.
- **Exact signed bytes:** verify signatures over the exact agreed representation before parsers or middleware alter contents.
- **Freshness and anti-replay:** timestamps/nonces/event IDs, expiration rules, deduplication—never rely solely on IP allowlists or secret URLs.
- **State transition rules:** a validly signed event does not blindly mutate any invoice; cross-check amounts, currency, accounts, tenant, and current state.
- **Idempotency and reconciliation:** webhooks arrive duplicated, out of order, or late; specify deterministic handling.
- **Responses and logs:** omit sensitive details in external error replies while logging safe forensic context.

For instance, if an event carries a valid signature yet references a transaction **owned by another tenant**, the backend must still verify the binding between the partner account, tenant, and transaction. That combines **Open Design, authorization, and defense in depth**.

## 10. Evaluating Dependency and Layer Failures

Trustworthy interface descriptions go beyond happy paths. Include a table defining **which invariants hold when components fail**.

| Failure | Insecure Behavior | Behavior Requiring Specification for Review |
| --- | --- | --- |
| Identity provider unavailable | Trust client-supplied `userId` | Create no sessions and run no auth-required actions unverified |
| PDP timeout | Temporarily allow to avoid latency | Block or defer sensitive tasks; distinguish `Deny` vs. `Indeterminate` in logs |
| Gateway drops middleware on new route | Trust frontend already blocked it | Backend enforces mandatory action/resource checks |
| DB fails to verify tenant | Query omits filter to return rows | Never read/write unverified-scope resources |
| Stale `Permit` in authz cache | Allow indefinitely | Specify TTL, scope, policy version, and revocation bounds per risk |
| Worker gets malformed job schema | Ignore corrupt fields, run with wide defaults | Reject or quarantine job; generate no files/payments |
| File created, status update fails | Return predictable public storage path | Keep file in private store; handle recovery/cleanup safely |
| Duplicate or out-of-order webhook | Apply transfer/status twice | Enforce event IDs, idempotency, state reconciliation |
| Audit failure | Disable authz or fake log success | Follow business mandate: retain permission checks, halt audit-required actions |
| Service account compromised | Read all tenants or alter global policies | Bound service rights, segment data, revoke credentials |

**Do not assume every system must return identical HTTP codes.** `503`, `403`, `404`, or `409` depend on context, while the invariant holds uniformly: **no unverified permission, no sensitive execution**.

### Keeping Error Handling Free of Magic Secrets

If an anti-abuse control works only because nobody knows a magic string, seeing that string in logs or guessing it breaks the control. Instead, build explicit policies around **token scopes, rate limits, authorization, state checks, and service privileges**. Errors should give clients enough information to react without exposing private keys, tokens, internal data, or sensitive paths.

## 11. What Role Does "Security by Obscurity" Have?

**Obscurity (hiding details)** can sometimes raise attacker effort: unadvertised admin ports, unpredictable resource names, or minimal metadata reduce discoverability and reconnaissance info.

However:

- **Never replaces access control:** if knowing a path lets anyone delete data, authorization is missing.
- **Never replaces secret management:** signing keys and passwords still need guarding; open design never means publishing secrets.
- **Never replaces independent validation:** unpublished custom algorithms can harbor undetected flaws.
- **Never replaces privilege limits:** a worker able to read all customer records remains dangerous even if its role name is secret.

Open Design does not require disclosing details that create needless operational risk, nor does it force open-sourcing software. The goal is **designs that can be inspected, tested, and remain secure assuming the mechanism is known**. Publishing docs or source aids review, yet never guarantees security without ongoing maintenance and testing.

### Separating Publicly Disclosable Logic from Protected Material

| Example | Safe Not to Hide | Must Be Protected |
| --- | --- | --- |
| Token signatures | Standard algorithms, claim schemas, verification rules | Private/MAC keys, issuance/revocation processes |
| Invoice authorization | Actor/action/resource/tenant rules | Invoice contents and personal data |
| File download API | Documented paths, permission rules, lifetimes, limits | Active capability tokens/links when treated as secrets by policy |
| Webhooks | Signing construction, timestamp, event ID, verification | Verification keys, partner credentials |
| Cloud administration | Approval flows, quotas, audit mandates | Admin credentials and sensitive operational specifics |

A helpful review question: **"If the system description falls into an unauthorized user's hands, which security invariants still hold?"** If the answer rests largely on them not reading the docs, redesign the mechanism.

## 12. Designing Security Tests from the Public Interface

A design can be evaluated externally when it has **clear contracts and observable invariants**. Separate:

- **Contract tests:** do responses match documented schemas, status codes, and constraints?
- **Authorization tests:** can an actor execute permitted actions on authorized resources while being blocked on others?
- **Negative/fault tests:** do malformed inputs, missing rights, and failing dependencies fail securely?
- **Stateful/integration tests:** do multi-step sequences create illegal states or side effects?
- **Differential tests:** do gateways, backends, workers, and API versions interpret inputs identically under the contract?

Run tests **in controlled environments with authorized test accounts and datasets**. When probing rate limits or saturation, use small thresholds and pre-allocated quotas—never flood production services.

### 12.1. Public-Interface Test Matrix

| ID | Scenario | Outcome to Prove |
| --- | --- | --- |
| O01 | User A reads authorized invoice A | Returns permitted fields only; leaks no out-of-contract data |
| O02 | Unauthenticated API call | Rejected; no sensitive data or side effects |
| O03 | Valid session, user A calls invoice B's ID | Returns no unauthorized content or metadata |
| O04 | Same tenant, user lacks `invoice.export` | Creates no export job even with `invoice.read` |
| O05 | Client adds `role=admin` or `tenantId=B` in body | Self-asserted data grants zero privilege |
| O06 | Invalid ID or unknown/duplicate keys in input | Rejected per schema; never reinterpreted downstream |
| O07 | PDP returns timeout/`Indeterminate` | Creates no jobs or data leaks; failure logged |
| O08 | API errors midway through workflow | Zero unauthorized side effects in DB, queue, storage |
| O09 | User A guesses or knows B's `jobId` | Cannot view B's detailed status or download B's file |
| O10 | User permissions revoked prior to download | Enforces published revocation and timing policy |
| O11 | Private file in storage, client knows object key | Direct unauthorized access denied |
| O12 | Signed download URL expired or scope-tampered | Denied outside scope/lifetime; sensitive tokens unlogged |
| O13 | Webhook lacks valid signature or repeats event | No illegal state transitions, no duplicate runs |
| O14 | Concurrent state-changing requests | No illegal transitions or double side effects |
| O15 | Legacy routes, old API versions, alternate SDK paths | Upholds identical permission and data invariants |
| O16 | Worker gets wrong-tenant/wrong-snapshot or duplicate job | Issues no unauthorized files; bounded retries/idempotency |
| O17 | Error output touches unauthorized resource | Leaks no private data, stack traces, credentials, or sensitive policies |
| O18 | Exceeds size/quota/timeout limits | Bounded safely; no disproportionate service degradation |
| O19 | Private responses traversing cache/CDN | Never serves one user's/tenant's response to another |
| O20 | Full mechanism docs known without credentials | Sensitive operations remain impossible |

Treat these tests as **implementable acceptance criteria**; test O20 cannot prove absolute security, yet prevents teams from relying on hidden endpoints/algorithms. Re-verify invariants across new releases and library/gateway upgrades.

### 12.2. Pseudocode for Resource-Level Authorization Tests

```ts
// Business-level TypeScript illustration; fixtures and API client are conceptual.
test("knowing invoiceId does not grant read access", async () => {
  const userA = await fixtures.sessionForTenant("A");
  const invoiceB = await fixtures.invoiceForTenant("B");

  const result = await api.getInvoice(userA, invoiceB.id);

  expect(result.status).not.toBe(200);
  expect(JSON.stringify(result.body)).not.toContain(
    invoiceB.sensitiveMarker
  );
});

test("policy failure does not create an export job", async () => {
  policy.stubDecision("INDETERMINATE");
  const userA = await fixtures.sessionWithPermission(
    "A", "invoice.export"
  );
  const invoiceA = await fixtures.invoiceForTenant("A");
  const before = await jobs.countForInvoice(invoiceA.id);

  const result = await api.createInvoiceExport(userA, invoiceA.id);

  expect(result.status).not.toBe(202);
  expect(await jobs.countForInvoice(invoiceA.id)).toBe(before);
});

test("knowing another user's jobId cannot download the file", async () => {
  const userA = await fixtures.sessionForTenant("A");
  const jobB = await fixtures.completedExportForTenant("B");

  const result = await api.downloadExport(userA, jobB.id);

  expect(result.status).not.toBe(200);
  expect(result.body).not.toContain(jobB.sensitiveMarker);
});
```

Strong test suites inspect **downstream state after API responses**, verifying no job exists, no file went public, no email fired, and no payment status changed. Checking `403` alone can miss side effects triggered prior to authorization.

### 12.3. Fuzzing and Invariant-Based Probing

Once a public contract defines schemas, generate valid and invalid mutations to test:

- Long strings, out-of-range numbers, deeply nested JSON, duplicate keys, or wrong types;
- Differing path/encoding interpretations between proxies and backends;
- Duplicate headers, mismatched content types, malformed inputs;
- Repeated requests or out-of-order state invocations;
- Actor/resource pairs spanning multiple tenants and roles.

**Property-based testing** expresses invariants directly: for any `principal` lacking rights on invoice X, calling any valid variant of read/export routes on X produces zero unauthorized data or jobs. **Fuzzing** excels at catching parsing flaws, crashes, and resource exhaustion, yet never replaces semantic authorization analysis.

## 13. Workflow for Evaluating Designs via Public Interfaces

### Step 1: Select Scope and High-Value Assets

Inventory primary endpoints, API versions, webhooks, download paths, SDKs, and related background jobs. Attach assets, sensitivity, actors, and side-effect flows to each interface—never inspect only routes shown on the main UI.

### Step 2: Gather Contracts, Not Only Happy-Path Samples

Collect API/schema specs, auth rules, permission and state tables, error policies, quotas, versioning, and token/link issuance and revocation flows. If a condition lives only in a developer's head or an undocumented flag, reviewability suffers.

### Step 3: Map Trust Boundaries and Threat Model

Flag client/partner-controlled fields, points turning data into permission decisions, identity/tenant sources, worker rights, and places emitting data or mutating state. Include at least one scenario where "the caller knows the full contract but holds no authorization."

### Step 4: Write Invariants and Match Against Interface Behavior

State clear criteria like "A cannot read B," "missing rights create no jobs," "expired URLs cannot download," "duplicate webhooks do not re-execute." Bind each to endpoints, fields, check points, and observable tests.

### Step 5: Run Negative and Dependency-Failure Tests

Exercise invalid sessions, wrong tenants, wrong roles, malformed inputs, timeouts, illegal states, revoked access, legacy routes, and error-path side effects. Use synthetic data and techniques matching authorized test scopes. **Never infer from one passing test that all internal boundaries hold.**

### Step 6: Reconcile with Internals Where Conclusions Require It

Inspect code/services, IAM, DB, gateways, queues, serializers, object storage, key management, and logs per risk. In multi-tenant flows, confirm tenants stem from trusted sources and DB/service accounts lack cross-boundary escape rights.

### Step 7: Record Outcomes, Owners, and Release Conditions

Review outputs should list verified invariants, open gaps, impact, owners, needed tests, risk acceptance/remediation decisions, and re-review dates. **Never approve** a critical security requirement solely because "nobody knows that endpoint."

## 14. Limits of Public-Interface Evaluation

Public-interface reviews force designs into **explicit behavior** and expose observable bugs, yet certain truths **cannot be proven purely via API calls**:

| Question | Visible via Public Interface? | Internal Evidence Required |
| --- | --- | --- |
| Are tokens strictly verified? | Test select valid/invalid tokens | Verifier config, trust chain, key rotation, claim policies |
| Is tenant isolation comprehensive? | Test representative actor/resource pairs | DB policies, query scoping, runtime rights, batch paths |
| Are there zero permission bypasses? | Inventory known public interfaces | Route inventory, middleware mapping, CLI/worker/admin paths |
| Are encryption and keys properly managed? | Observe protocols and published claims | Key management, algorithm config, secret access rights |
| Are dangerous race conditions absent? | Send concurrent requests in tests | State machine, transaction/isolation levels, locks, idempotency |
| Are error paths side-effect-free? | Inspect observable test resources | DB/queue/audit/storage checks and rollback/cleanup |
| Is data deleted per policy? | Success responses on select calls | Backups, retention, replica deletion, storage permissions |
| Is blast radius contained if compromised? | Observe external service limits | Effective permissions, network segmentation, sandboxes, secrets |

An accurate conclusion reads: **"Verified invariants X, Y, Z across the interface in the stated environment and version; internal risks A, B require supplementary evidence."** Never claim "the design is definitely secure" simply because automated API requests passed.

### When to Prioritize White-Box Review?

When systems process sensitive data, high admin privileges, financial transactions, multi-tenancy, custom cryptography, or background jobs hard to observe from APIs, evaluate **internal code, configurations, and architecture**. Open Design supports making mechanisms **verifiable**, never restricting teams to black-box testing alone.

## 15. Sustaining Open Design as Interfaces and Policies Evolve

A clean v1 contract loses value if v2 quietly adds a bypass path or extra fields. Embed public-interface review into change management:

1. **Versioning:** track which endpoints, scopes, and schemas each version exposes; never leave uncontrolled legacy versions active forever.
2. **Contract change review:** adding a field, state, token type, download link, or format requires reviewing data and privilege impact.
3. **Default deny:** new actions/roles must not inherit old permissions implicitly by grouping; require explicit policy decisions.
4. **Deprecation:** schedule retirement of old routes or auth schemes, notify legitimate callers, and verify old routes are genuinely disabled.
5. **Distinguish config from code:** changes to feature flags, IAM, gateway rules, or policies need owners and tests—not just app code reviews.
6. **Monitor effective permissions:** whenever service accounts or external policies expand, re-assess interface abuse impact.
7. **Traceability:** link each security requirement to concrete contract/integration tests and deployed implementations.

### Warning Signs During Development

| Change | Why Re-Review? | Evidence to Require |
| --- | --- | --- |
| Adding `GET /v2/exports/{id}` | New route may omit middleware or download checks | Multi-actor/tenant authz tests and route middleware mapping |
| Adding `ownerId` to request body | Clients may attempt changing owners or tenants | Verify owner from trusted source; mass-assignment tests |
| Setting `debug=true` in production | Responses may leak stack traces or configs | Prove clients cannot toggle it; safe debug policy |
| Allowing `XML` alongside `JSON` | Introduces new parser, interpretation quirks, risky features | Threat model, parser bounds, differential tests |
| Introducing custom token algorithms | Design assumptions and key management unclear | Standard crypto review, validation, rotation rules |
| Caching `Permit` to cut latency | Stale access may survive revocation | TTL, scope, invalidation, fail-secure tests |
| Allowing direct object-storage downloads | Shifts boundary from API to capability/storage | Policies, URL scope, expiry/revocation, bucket permissions |
| Keeping "internal-only" legacy endpoints | "Internal" paths can be reached directly or via compromised IDs | Inventory, authn/authz, network controls, retirement plan |

### Evaluation Evidence Instead of Claiming "Protected"

For every sensitive interface, maintain a concise record:

| Attribute | Example Content |
| --- | --- |
| Interface | `POST /invoices/{id}/exports` |
| Actor | Verified user belonging to the invoice's tenant |
| Action | `invoice.export` |
| Resource | Invoice ID within verified tenant |
| Invariant | Zero cross-tenant exports; permission errors create no jobs |
| Enforcement points | API/PEP, worker, query bounds, storage |
| Failure behavior | `Deny` and `Indeterminate` create zero executable jobs |
| Tests | O03, O04, O07, O09, O16 |
| Internal evidence | Policy contract, worker IAM, DB tenant constraints |
| Owner | Assigned accountable team |

Note that **naming three protection layers does not prove independence**. Reviewers must verify they do not all rely on a single client-supplied `tenantId`, shared admin role, or fragile common config.

## 16. Sample Architecture Decision Record (ADR)

**Context:** A team is building a multi-tenant report export API. One proposal suggests returning very long export URLs and keeping their construction unpublished to prevent users from accessing each other's files. Downloads would lack further authorization, and workers would use an account able to read every tenant.

**Option A — Rely on URL/ID secrecy as primary control:** minimal code changes, yet security depends on paths or URL construction staying secret. Once leaked, nothing limits access.

**Option B — Explicitly define a scoped capability:** generate URLs using standard signing/verification scoped to one object with tight expiration, least privilege, and risk-aligned revocation. Capability issuance is strictly governed.

**Option C — Verify identity and permissions at the download API:** URLs or IDs merely address resources; backend verifies actor, scope/tenant, and active permissions before streaming files from private storage.

**Illustrative decision:** choose C for sensitive financial data requiring near-real-time revocation; optionally permit B with added limits for approved short-lived download cases. **Reject A as primary control.** Workers run with narrow service permissions and release outputs only for valid jobs.

**Invariants:** knowing `jobId`, object key, token format, or API docs grants zero unauthorized reads; whenever download rights cannot be verified, return no content.

**Trade-offs:** C adds per-download policy evaluation overhead and requires PDP availability planning; B cuts backend lookups yet complicates immediate revocation in some setups. Document assumptions and URL lifetimes explicitly.

**Verification:** test cross-tenant access, leaked URLs, revoked rights, expired links, PDP timeouts, worker job spoofing, and non-public object storage; audit effective runtime privileges.

**Residual risks:** attackers hijacking valid sessions or service accounts act within granted scope; mitigate with risk-based MFA/session limits, monitoring, tight scopes, and narrow rights. Once files are legitimately downloaded, technical revocation cannot delete copies already saved by recipients.

**Re-evaluation triggers:** changing data sensitivity, file-sharing models, revocation mechanisms, CDNs, or storage platforms.

This ADR demonstrates **Open Design does not lock into one single access pattern**. It requires **mechanisms and trade-offs to be explicitly justified and sound under public scrutiny**, rather than hoping adversaries miss URLs or token formats.

## 17. Practice Exercise: Evaluating an API with "Secret" Design

**Context:** A learning platform delivers exams and certificates across organizations. Current design:

- `GET /internal/certificates/{id}` returns a PDF to anyone knowing the ID; developers claim it is safe because the UI omits the URL.
- `POST /export` takes `userId`, `tenantId`, and `reportType` directly from JSON.
- Frontend hides the export button when `isAdmin=false`; backend checks only that a session exists.
- A background worker writes output files into a bucket with predictable, long-lived URLs.
- Webhook `POST /events/completed` accepts `{"certificateId":"...", "completed":true}` without verifying origin.
- When the policy service fails, the API falls back to the last cached `Permit` with no clear expiration.
- No error contract is published; on export errors, workers may regenerate files and email repeatedly.

**Learner tasks:**

1. **List assets and actors:** certificates, learner data, PDFs, export rights, tokens, and which inputs external actors control.
2. **Draw a trust-boundary diagram** spanning browser → API → policy → queue/worker → storage → downloader and partner webhook.
3. **Identify at least six obscurity- or misplaced-trust assumptions**, stating impact if endpoints and formats become public to unauthorized callers.
4. **Propose a public interface contract** for export: method, path, inputs, outputs, authN, object-level authZ, states, timeouts, and quotas.
5. **Design the file-download mechanism:** choose API-time authorization or scoped capability URLs; explain lifetime, revocation, and link-sharing leakage.
6. **Specify a webhook authentication mechanism** and post-verification business state checks, including duplicate or late events.
7. **Write six negative test cases** covering cross-tenant access, wrong role, client-asserted `isAdmin`, invalid webhook, PDP timeout, and leaked download URLs.
8. **List three internal pieces of evidence** to inspect after black-box tests pass, such as storage config, worker rights, tenant origin, or data-layer bounds.
9. **Draft a short ADR** covering decision, trade-offs, residual risks, and re-review triggers when adding a new export format.

### Comparison Hints

A sound design never treats `/internal/` paths as protection if callers can reach the endpoint; never lets frontends assert `isAdmin`; never treats client-sent `tenantId` as authority. Before exporting, verify identity and permissions over **the specific certificate, learner, or dataset**. Workers verify trusted job origin, save files privately, and allow downloads only through authorized paths.

For webhooks, matching JSON schema **proves no sender origin**; require authentication, replay controls, and business-state verification. On PDP failures, never enqueue jobs using unscoped or unbounded cached `Permit` values. Bound retries and logging; API error codes mean nothing if emails or files already went out.

## 18. Checklist for Evaluating Designs via Public Interfaces

1. If unauthorized callers know **all API docs and endpoint names**, which security invariants still enforce?
2. Are **documented interfaces** distinguished from **Internet-exposed interfaces**, with appropriate access restrictions on each?
3. Does every action define clear **actor, permission, resource, tenant, and enforcement points**?
4. Are fields like `role`, `owner`, `tenantId`, or `approved` verified from trusted sources rather than client claims?
5. Are **object-level** permissions enforced rather than checking tokens/sessions alone?
6. Do inputs define schemas, bounds, and parse-error behavior, and do outputs filter fields by permission?
7. When policy returns `Deny`, `NotApplicable`, `Indeterminate`, timeout, or corrupt data, does the system **fail securely**?
8. Do async jobs, download URLs, webhooks, callbacks, admin paths, or legacy routes introduce control bypasses?
9. Where are secrets used? Does safety rely primarily on **secret routes/algorithms** rather than verifiable keys and policies?
10. For capability URLs, are issuance rights, scope, lifetime, sharing risks, and revocation precisely defined?
11. Do tests verify cross-tenant access, missing rights, error messages, retries, replays, bad states, odd payloads, and side effects?
12. Have **effective permissions** of workers, databases, storage, and pipelines been inspected rather than trusting role names or paper configs?
13. Are contracts and tests updated whenever API versions, scopes, parsers, caches, or export paths are added?
14. Are limitations that **cannot be concluded from black-box review** recorded alongside required internal evidence?
15. Does every key decision have an owner, ADR, acceptance criteria, and re-evaluation schedule?

## Key Takeaways

**Evaluating designs via public interfaces** tests whether a security mechanism **remains sound when others know its contract and behavior**. Under **Open Design**, systems never substitute hidden URLs, API names, or algorithms for authentication, authorization, and secret management. Specify **actors, actions, resources, trust boundaries, inputs/outputs, states, and errors**, then test both valid calls and denials, background jobs, downloads, and webhooks. Reconcile public-interface findings with **code, policies, infrastructure rights, and runtime data** whenever risk demands. An explainable, verifiable design is the foundation for sustaining secure design principles before and after deployment.
