# Time-Bound Authorization

## 1. How Does a Temporary Permission Become a Permanent One?

A learning platform needs to let a visiting lecturer view the gradebook of class `course-42` for one week to assist with evaluation. An administrator creates the grant:

```json
{
  "userId": "teacher-temp",
  "role": "grade-reviewer",
  "courseId": "course-42",
  "expiresAt": "2027-01-15T00:00:00Z"
}
```

The admin UI displays "Access expires on Jan 15." Yet the backend checks only `role=grade-reviewer`, ignoring `expiresAt`. A worker queued prior to expiration keeps exporting the entire gradebook after that date. A signed report-download link carries a lifetime longer than the creator's permission. Meanwhile, the API's permission cache has no expiration mechanism.

**An `expiresAt` field does not automatically make a permission time-bound.** Only when every path exercising the permission checks validity at the right time, and derived capabilities never outlive allowed limits, does a system genuinely restrict temporary privileges.

**Time-bound authorization/delegation** is a design in which a subject is granted **a defined set of actions with an explicit scope, start/end boundary, and revocation rules**, rather than receiving unbounded privileges. Time bounds must be reflected across **granting, evaluating, using, and terminating** permissions.

This lesson belongs to the **Authorization design** chapter of the `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES` module. The topic applies **least privilege, secure defaults, defense in depth, fail-secure error handling, trust boundary identification, and attack surface reduction** from architectural decisions prior to implementation.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **time-bound authorization**, **token expiration**, **session expiration**, **task assignments**, and **standing privileges**.
2. Design grants with `subject`, `action`, `resource`, `scope`, `issuer`, `notBefore`, `expiresAt`, rationale, and revocation state.
3. Constrain delegated rights to be neither broader nor longer-lived than the **grantor's authority** per policy.
4. Choose how to verify permissions for HTTP requests, jobs/queues, WebSockets, internal APIs, file downloads, and data queries.
5. Explain limits of JWTs, signed tokens, pre-signed URLs, caches, clock skew, and revocation mechanisms.
6. Build a test matrix covering expiry, revocation, scope, point-in-time checks, TOCTOU, and fail-secure scenarios.

## 2. Distinguishing Permissions, Credentials, Sessions, and Capabilities

The concepts below are related yet not identical:

| Concept | Represents | What Must Not Be Inferred |
| --- | --- | --- |
| **Authorization grant** | Permission to perform an action within a resource/scope and time window | Mere existence of a record guarantees every API checks it properly |
| **Authentication credential** | Password, certificate, bearer token, key | Successful authentication means every action is permitted |
| **Session** | Login session with its own lifecycle | An active session means every delegated grant remains active |
| **Access token** | Proof for APIs to verify identity/scope per protocol | Unexpired token means granted rights cannot be revoked |
| **Refresh token** | Mechanism to obtain new credentials per policy | Automatically renews an expired grant |
| **Capability** | Proof usable to exercise a specific privilege | Holding the string removes the need to check audience/scope/expiry |
| **Pre-signed URL** | URL carrying resource access bounded by signature/policy | Always instantly revocable after issuance |
| **Job authorization** | Authority to run asynchronous work | Job created before expiry may run indefinitely |

For instance, the visiting lecturer may hold a valid login session on Jan 16 while their course-viewing grant expired at `2027-01-15T00:00:00Z`. The API must deny viewing the course unless another valid permission basis exists. Conversely, a user may still hold course-viewing rights while their access token has expired and needs re-authentication/token refresh per protocol.

**Time-bound authorization limits business capabilities; credential TTL is only one supporting tool.**

## 3. Why Should Permissions Expire?

### 3.1. Shrinking the Window of Abuse

An administrative role created for incident support left standing permanently opens months of misuse potential. Short-lived permissions bound the **risk window**, especially if an account or token is compromised.

### 3.2. Aligning with Delegation Purpose

Someone invited to grade one exam period should not automatically read next term's submissions. Time-bounded grants make purpose and end points auditable.

### 3.3. Reducing Forgotten Accounts and Standing Privileges

Contractors, visiting lecturers, incident responders, or trial services finish work and leave. Self-expiring grants reduce **standing privilege** and reliance on humans remembering manual revocations.

### 3.4. Bounding Downstream Delegation Effects

A service given 10-minute authority to export a class report must never mint URLs or tokens capable of reading every field for 30 days.

### 3.5. Supporting Approval Workflows

Elevated privileges can be granted only with a request, approval, rationale, scope, and clear expiration (**just-in-time access**, or JIT access), keeping least privilege as the default.

**Limitation:** short TTLs only limit duration; they do not fix broken policies, missing object-level authorization, immediately compromised tokens, or systems that ignore expiry checks.

## 4. Structure of a Verifiable Grant

Never represent sensitive delegation via `isTemporary: true` and an unscoped `role: admin`.

### Conceptual Grant Template

```json
{
  "grantId": "grant-1842",
  "subjectId": "teacher-temp",
  "issuerId": "training-admin-7",
  "action": "grades.review",
  "resourceType": "course",
  "resourceId": "course-42",
  "tenantId": "school-a",
  "notBefore": "2027-01-08T00:00:00Z",
  "expiresAt": "2027-01-15T00:00:00Z",
  "status": "ACTIVE",
  "parentGrantId": null,
  "reasonRef": "support-case-73",
  "createdAt": "2027-01-07T10:30:00Z"
}
```

| Field | Meaning | Control |
| --- | --- | --- |
| `grantId` | Grant identifier | Never treat ID alone as proof of authorization |
| `subjectId` | Who receives permission | Verify exact request subject |
| `issuerId` | Who issued the grant | Verify issuer is permitted to grant this privilege type |
| `action` | Granted capability | Prevent caller from widening to broader actions |
| `resourceType/resourceId` | Permitted resource | Load resource authoritatively and bind scope |
| `tenantId` | Tenant boundary | Reconcile against trusted resource/membership |
| `notBefore` | Start time | Not valid before this timestamp |
| `expiresAt` | End time | No longer valid at or after this timestamp |
| `status` | ACTIVE/REVOKED per lifecycle | Revocation can terminate early |
| `parentGrantId` | Delegation parent if any | Must not exceed parent rights/duration |
| `reasonRef` | Ticket/justification | Audit and review, not authority by itself |

**Critical contract:** grant metadata is managed by an authoritative system. Grantees must never modify `expiresAt`, `issuerId`, `action`, or `status` via profile requests.

## 5. Time Semantics: Start, End, and Time Zones

Define validity as a **half-open time interval**:

\[
\text{validTime}(g,t) = (g.\text{notBefore} \le t) \land (t < g.\text{expiresAt})
\]

and require `notBefore < expiresAt` along with maximum duration limits per grant type.

### Concrete Example

```text
notBefore = 2027-01-08T00:00:00Z
expiresAt = 2027-01-15T00:00:00Z

2027-01-07T23:59:59Z -> not yet valid.
2027-01-08T00:00:00Z -> valid if other conditions hold.
2027-01-14T23:59:59Z -> still valid.
2027-01-15T00:00:00Z -> expired.
```

### Decisions That Must Be Clarified

- **Time source:** server/PDP relies on a trusted clock, never accepting `now` from clients.
- **Time zones:** store and compare timestamps with explicit timezone; UTC generally avoids ambiguity.
- **UI input:** if admins enter local dates, convert properly and handle Daylight Saving Time (DST) transitions where regions observe DST.
- **Units:** never mix Unix epoch seconds with milliseconds, and avoid storing `expiresAt` in ambiguous date formats.
- **Clock drift:** synchronize clocks, monitor drift, and define acceptable clock skew limits.
- **Evaluation point:** must permissions hold at request start, at commit, throughout a stream, or until capability issuance?

"Until the end of Jan 14 in Vietnam" differs from "until 00:00 UTC Jan 15." Never use timezone-naive date formats for security decisions.

## 6. TTL, Not-Before, and Expiry Must Not Be Arbitrarily Chosen

Grants often take `notBefore`, `expiresAt`, or `ttlSeconds`. If accepting TTL from callers, the system must enforce a **maximum bound** and compute expiration from the server clock.

```text
requestedTtl = 48h
maxTtlFor(temporary-grade-reviewer) = 8h

Do not do:
  expiresAt = now + requestedTtl (unbounded)

Required:
  is requestedTtl valid per policy?
  duration <= max allowed TTL?
  duration <= grantor's own remaining grant (if required)?
  duration <= resource and workflow bounds?
```

If an issuer requests an excessively long duration, **reject** it and require resubmitting per contract, rather than silently truncating and misleading the user. If policy prescribes clamping, return the actual granted expiration and log it in audits.

### Never Let `expiresAt=null` Become Permanent Authority

For grant types requiring expiration, missing, unparseable, or unverifiable timestamps must be rejected; never default `null = never expires`.

### Maximum Lifetimes Depend on Sensitivity

Reading non-sensitive metadata and altering published grades carry different risks. No single TTL suits all actions; choose based on data sensitivity, impact, revocability, execution speed, and organizational policy.

## 7. Scope: Short Lifetimes Do Not Compensate for Overbroad Rights

A five-minute token permitting `grades.*` across every tenant can still inflict massive damage in five minutes.

### Six Dimensions Typically Needing Bounds

1. **Subject:** specific user or workload receiving access.
2. **Action:** `grades.review` differs from `grades.publish`, `grades.edit`, or `roles.assign`.
3. **Resource:** one class, report, or conditioned record set.
4. **Tenant/organization:** strictly the scope the issuer may grant.
5. **Audience/recipient:** which service accepts the credential/capability.
6. **Time:** not before `notBefore`, strictly before `expiresAt`, plus revocation policy.

**Purpose, environment, object state, data type, and sensitivity level** may also be needed. Pick dimensions serving the business need rather than minting an all-permission super-token.

### Tight Scoping Example

```text
Subject: teacher-temp
Action: grades.review
Resource: course-42
Tenant: school-a
Audience: learning-grades-api
Time: 2027-01-08T00:00:00Z <= now < 2027-01-15T00:00:00Z
Additional:
  account ACTIVE
  grade not permanently deleted
  no explicit REVOKE on grant or parent
```

A principal holding broad rights elsewhere **does not automatically** qualify for this action/resource; the PDP evaluates only applicable grant bases.

## 8. Grant Issuance: Grantors Need Valid Authority

Do not check only the recipient; **grant creation itself is a sensitive action**.

```text
Actor/issuer: admin-A
Action: grants.create
Subject: teacher-temp
Requested privilege: grades.review on course-42
Requested window: 7 days
```

The PEP for `grants.create` must check:

- Is the issuer authorized to grant `grades.review` in this course/tenant?
- Is the issuer allowed to **delegate** that right, or only exercise it personally?
- Is the requested role/resource in the allowlist of delegable privileges?
- Is the duration within maximum bounds and not exceeding parent authority per policy?
- Are independent approval, rationale, ticket, and separation of duties required?
- Are self-escalation and conflicts of duty blocked?
- Is an audit logged covering requester, approver, grantee, scope, and expiry?

**Being permitted to view grades does not automatically allow granting grade-viewing access to others.** Delegation requires a distinct capability.

## 9. Derived Delegation: Child Grants Must Not Be Broader or Longer Than Parents

Suppose user A holds permission to export class X grades until 10:00. A delegates to a worker to run a task; the worker must not receive access until 12:00 or access class Y.

### Delegation Invariants

```text
child.actions  subset of parent.delegatableActions
child.resource subset of parent.resourceScope
child.tenant   within parent.tenantScope
child.audience allowed by parent delegation policy
child.notBefore >= parent.notBefore
child.expiresAt <= parent.expiresAt
child.maxDepth   constrained by policy
```

**Enforce parent–child constraints when policy models dependency on parent authority.** An organization-approved decision may retain independent validity even if the proposer leaves; never conflate the two models.

### Delegation Chain Risks

```mermaid
flowchart LR
    O["Organization: policy source"] --> A["Admin A: time-bound privilege"]
    A -->|"grants.create per policy"| G["Grant for Teacher T"]
    G -->|"bounded export delegation"| W["Job/worker capability"]
    W --> R["Scoped report"]
    A -.->|"Cannot exceed action/expiry"| X["Out-of-scope privilege"]
    G -.->|"Cannot self-extend TTL"| X
```

Every derived grant must **preserve attenuation**: it may only narrow along policy-required dimensions. If a parent is revoked, child invalidation rules must be defined and enforceable.

## 10. Authorization Timeline from Issuance to Revocation

```mermaid
sequenceDiagram
    participant A as Administrator
    participant P as Grant use case + PEP
    participant D as PDP / policy
    participant G as Grant store
    participant U as Temporary teacher
    participant R as Grades API
    A->>P: Request grades.review, course-42, 7 days
    P->>D: May issuer call grants.create for this scope?
    D-->>P: ALLOW
    P->>G: Create ACTIVE grant with notBefore/expiresAt
    U->>R: GET grade in course-42
    R->>D: Check actor/action/resource/time/grant
    D->>G: Load grant state + validity
    G-->>D: ACTIVE, unexpired
    D-->>R: Scoped ALLOW
    R-->>U: Only permitted data
    Note over A,R: Reaches expiresAt or revoked
    A->>P: Revoke grant
    P->>G: Mark REVOKED and bump version
    U->>R: Retry read
    R->>D: Re-check permissions
    D-->>R: DENY
    R-->>U: Reject, return no data
```

This diagram does not promise instant revocation: if tokens, caches, or offline delegations exist, **effective propagation lag** must be documented and tested. Updating the grant store affects only paths that actually consult that state.

## 11. Grant States: Not Yet Active, Active, Expired, Revoked

A clean design never lets clients set `ACTIVE` or `REVOKED` themselves. Effective status can be derived from **stored status + time + policy**.

| Situation | Usage Outcome | Reason |
| --- | --- | --- |
| `now < notBefore` | DENY | Not yet active |
| `notBefore <= now < expiresAt` and ACTIVE | May proceed to evaluate permissions | Still check scope, issuer, resource, policy |
| `now >= expiresAt` | DENY | Expired |
| REVOKED even before expiry | DENY | Revoked early |
| Issuer/parent lost authority under dependent model | DENY | Authority source invalidated |
| Resource deleted or transitioned to disallowed state | DENY | Object condition failed |
| Cannot read grant store/PDP | UNAVAILABLE | Cannot prove permission |

Storing `status=EXPIRED` can aid queries/UX, yet **never depend on a cron job flipping status to EXPIRED on time** to enforce denials. Checking `expiresAt` in the PEP/PDP must block access even if background cleanup has not run.

### Renewal Is Not a Simple Timestamp Edit

Extending `expiresAt` is **a new grant or privilege-editing action requiring policy**, potentially needing approvals, rationale, and issuer re-checks. Never let `PATCH /grant/:id {expiresAt: farFuture}` slip through ordinary profile-update rights.

## 12. Authorization at Request Time and Execution Time

At the **request entry point**:

1. Authenticate subject and bind tenant/resource.
2. Determine action from the use case, never from self-asserted flags.
3. Locate a valid grant; verify scope/time/revocation and remaining rules.
4. Only on `ALLOW`, read/write or issue derived capabilities.

Yet requests cross layers: Gateway → Grades API → worker → object storage. **Each place exercising a newly created capability may need a PEP**, especially as data/permissions evolve over time.

### Failure Example

```text
t1: Export API verifies active grant, creates job.
t2: Grant expires.
t3: Worker reads job and exports data because "job already exists."
```

This is valid only if policy **intentionally** treats a job approved at `t1` as an independent bounded delegation; if policy requires the creator to remain authorized at `t3`, the worker skipped a check.

**Define point-of-use semantics explicitly**, rather than letting workers guess.

## 13. A Token with `exp` Does Not Guarantee Permission Until `exp`

JWTs or signed tokens carry time claims like `exp` (expiration), `nbf` (not before), and `iat` (issued at). These hold value only when the token passes **signature/issuer verification, audience, allowed algorithms, validity window, and contract claims**.

### What Tokens Prove vs. Do Not Prove

| Provable When Verified Properly | Not Automatically Proven |
| --- | --- |
| Issued by trusted issuer and before `exp` | User is unsuspended or permissions remain unrevoked |
| Intended for right audience/purpose | User may access every object in the API |
| Scopes/claims attested by issuer at a past moment | Class assignments or object states remain unchanged |
| Credential designed with a TTL | Child rights or pre-signed URLs will not outlive bounds |

Never roll custom JWT signing/verification. Use maintained libraries configuring explicit issuer, audience, algorithms, key rotation, and claim checks per protocol standards.

### Long-Lived Tokens

Self-contained tokens remain acceptable until `exp` if verifiers do not query live revocation status. For sensitive permissions needing fast revocation, consider short-lived access tokens, introspection, denylists/revocation versions, or authoritative state lookups, balancing performance/availability trade-offs.

**An unexpired token is only one input, never the final ALLOW decision.**

## 14. Refresh Tokens, Session Extensions, and Re-Issuing Privileges

A subtle bug confuses credential refresh with delegated authority:

```text
Grant grades.review expires at 10:00.
Access token expires at 09:55.
Client uses refresh token at 09:54 and receives new access token until 10:54.
API checks only access token role/exp.
```

If the new token preserves scopes from an expired grant and the API never verifies the grant, privileges are unintentionally extended.

### Sound Rules

- When issuing new tokens, the issuer must check active policies and grants as required.
- If tokens represent grants, lifetimes and usage must bind to the grant per design, e.g., carrying `grantId` and capping `exp`.
- Resource servers must verify scope/action/resource and enforce revocations per chosen model, not just session lifetime.
- Refresh tokens have independent lifecycles and can be revoked/rotated. They **are not automatic renewal rights** for delegated grants.
- Session expiration does not necessarily cancel an independently approved job; policies must state that relationship clearly.

## 15. Pre-Signed URLs: Bounded File-Download Delegation

An API verifies an instructor may download a report and generates a pre-signed URL. This URL acts as a **bearer capability**: anyone holding it can use it within the scope and window allowed by signature/policy.

### Proper Sequence

```text
1. User requests report R.
2. Download PEP checks reports.download on R.
3. API resolves authoritative object key and policy TTL.
4. Storage signer issues URL scoped strictly to needed object/action.
5. API returns URL; guards against logs, analytics, and unintended sharing.
6. Storage verifies signature, conditions, and expiry on request.
```

### Common Mistakes

- URL expires after the source grant when policy bars derived rights from outliving the grant.
- URL signed for an entire prefix/bucket instead of one permitted object.
- URL leaks into logs, `Referer` headers, broad emails, or analytics.
- User is revoked yet the URL keeps working until TTL expires.
- Storage object gets made public to work around signature errors.
- URL gets cached/embedded in HTML readable by third parties.

**Pre-TTL revocation is rarely instant or simple.** Depending on storage/provider, it may require deleting/moving objects, changing bucket policies, rotating signing keys, proxying downloads through a PEP, or accepting the remaining window per contract. Never promise instant revocation if infrastructure cannot deliver it.

## 16. Temporary Permissions for Background Jobs and Queues

An export job has two critical moments: **creation** and **execution**. If the job runs after `expiresAt`, define who holds authority.

### Three Models—Do Not Mix Them

| Model | Meaning | Must Check |
| --- | --- | --- |
| **Revalidate at execution** | Creator must still hold rights when worker runs | Active grant, scope, resource/state, policy |
| **Bounded delegated job** | Job creation issues an independent bounded right per policy | Job capability scope, expiry, issuer, revocation |
| **Approved immutable snapshot** | Approval-time decision permits finishing the work | State, approval, input snapshot, processing window, provenance |

### What Job Records Can Store

```text
jobId, createdByPrincipal, action=grades.export,
tenantId, courseId, format,
authorizationMode,
grantId or delegationRef if applicable,
createdAt, expiresAt, state, version
```

Queues need only carry `jobId` and `eventId` when workers fetch context from a verified job store. **A job ID is not permission by itself**; workers must also check workload identity, scope, state, and time model.

### Concrete Scenario

```text
09:55: Valid teacher creates grade export job.
10:00: Teacher's grant expires.
10:07: Worker picks up job.
```

Under revalidate-at-execution, the worker must deny/not export. Under bounded delegation, the worker proceeds **only if the job holds a dedicated valid delegation until 10:15 permitted by policy**. If unspecified, never treat `jobCreatedBeforeExpiry=true` as unlimited authority.

## 17. Just-in-Time Access (JIT) and Privileged Rights

JIT access grants elevated privileges **only for an active task**, for the shortest needed duration, instead of permanent admin roles.

Example: an operations engineer needs to fix a grade publication error:

```text
Request:
  actor = support-operator
  action = grades.correctPublished
  resource = grade-91, tenant-A
  reason = incident-227
  duration = 30 minutes

Policy:
  is requester allowed to request?
  is an independent approver required?
  is self-approval forbidden?
  do quota/time window/maintenance window rules apply?

Grant:
  temporary role/capability, scoped to exact object
  expiresAt = min(policy max, approved window)
  audit and revocability.
```

### Mandatory Controls

- **Appropriate approval**; prohibit self-approval of sensitive privileges when policy forbids.
- **Separation of duties** for high-impact operations.
- **Constrain action and resource**, never granting "all-tenant superadmin" for a 30-minute task.
- **Verifiable termination**, not just hiding UI buttons.
- **Observability and auditing** before, during, and after the active window.
- **Emergency/break-glass**, if present, must be a separate controlled flow with rationale, never `skipAuth=true` on PDP failure.

## 18. PEP, PDP, and Time Sources Must Sit on the Right Trust Boundaries

```mermaid
flowchart TB
    CLIENT["Browser/partner: untrusted request"] --> API["API/Use case: PEP"]
    API --> PDP["PDP: actor-action-resource-context"]
    PDP --> GRANT[("Grant store: scope, time, state, parent")]
    PDP --> CLOCK["Trusted server time source"]
    PDP --> REL[("Membership/assignment/resource state")]
    API --> DB[("DB: scoped query/conditional update")]
    API --> JOB[("Job store")]
    JOB --> WORKER["Worker PEP at t2"]
    WORKER --> PDP
    WORKER --> STORAGE[("Private storage")]
    CLIENT -.->|"caller-supplied expiresAt"| PDP
```

**Gateways or frontends may inspect and display expiry for UX**, yet never replace PEPs at read/write points. A client-side SDK must never determine `now`, `isActive`, or extend permissions from localStorage.

With a central PDP, consumers need timeout, caching, versioning, and outage policies. With in-service PDPs, expiration logic must remain consistent across REST/GraphQL/workers/downloads and update cleanly on policy changes.

## 19. TypeScript Pseudocode: Evaluating a Time-Bound Grant

The snippet separates **validity semantics** from HTTP controllers. `actor` is an authenticated principal, `resource` comes from an authoritative source, and `clock` is a server time source.

```ts
type Action = "grades.review" | "grades.export";
type GrantState = "ACTIVE" | "REVOKED";

type VerifiedPrincipal = Readonly<{
  id: string;
  activeTenantId: string;
}>;

type Resource = Readonly<{
  id: string;
  tenantId: string;
  type: "course";
  state: "OPEN" | "ARCHIVED";
}>;

type GrantRecord = Readonly<{
  id: string;
  subjectId: string;
  action: Action;
  resourceId: string;
  tenantId: string;
  notBeforeMs: number;
  expiresAtMs: number;
  status: GrantState;
  parentGrantId: string | null;
  version: number;
}>;

type Decision =
  | { kind: "ALLOW"; grantId: string; grantVersion: number }
  | { kind: "DENY"; reasonCode: string }
  | { kind: "UNAVAILABLE" };

interface TrustedClock {
  nowMs(): number;
}

interface GrantRepository {
  findApplicable(input: {
    subjectId: string;
    action: Action;
    resourceId: string;
    tenantId: string;
  }): Promise<readonly GrantRecord[]>;
}

interface DelegationPolicy {
  // Verifies parent chain state/validity, depth limits,
  // parent-child scope, and other denies from authoritative sources.
  chainIsValid(grant: GrantRecord, nowMs: number): Promise<boolean>;
}

async function decideGrantAccess(
  actor: VerifiedPrincipal,
  action: Action,
  resource: Resource,
  grants: GrantRepository,
  delegation: DelegationPolicy,
  clock: TrustedClock
): Promise<Decision> {
  if (actor.activeTenantId !== resource.tenantId) {
    return { kind: "DENY", reasonCode: "WRONG_TENANT" };
  }
  if (resource.state !== "OPEN") {
    return { kind: "DENY", reasonCode: "RESOURCE_CLOSED" };
  }

  const nowMs = clock.nowMs();
  if (!Number.isSafeInteger(nowMs)) {
    return { kind: "UNAVAILABLE" };
  }

  let candidates: readonly GrantRecord[];
  try {
    candidates = await grants.findApplicable({
      subjectId: actor.id,
      action,
      resourceId: resource.id,
      tenantId: resource.tenantId
    });
  } catch {
    return { kind: "UNAVAILABLE" };
  }

  for (const grant of candidates) {
    if (grant.subjectId !== actor.id ||
        grant.action !== action ||
        grant.resourceId !== resource.id ||
        grant.tenantId !== resource.tenantId ||
        grant.status !== "ACTIVE") {
      continue;
    }
    if (!Number.isSafeInteger(grant.notBeforeMs) ||
        !Number.isSafeInteger(grant.expiresAtMs) ||
        grant.notBeforeMs >= grant.expiresAtMs ||
        nowMs < grant.notBeforeMs ||
        nowMs >= grant.expiresAtMs) {
      continue;
    }

    let parentValid: boolean;
    try {
      parentValid = await delegation.chainIsValid(grant, nowMs);
    } catch {
      return { kind: "UNAVAILABLE" };
    }
    if (!parentValid) continue;

    return {
      kind: "ALLOW",
      grantId: grant.id,
      grantVersion: grant.version
    };
  }
  return { kind: "DENY", reasonCode: "NO_VALID_GRANT" };
}
```

### What Is Right in This Design

- Never uses `req.body.expiresAt`, `req.body.actorId`, or browser clocks.
- Checks **exact** subject/action/resource/tenant, state, and interval.
- Rejects grants lacking valid timestamps; never treats `NaN` or `null` as unbounded.
- Evaluates parent–child chains separately; never lets children outlive parents when policy forbids.
- Distinguishes `DENY` from `UNAVAILABLE`; never turns exceptions into `ALLOW`.

### Where This Example Needs More for Production

- Must check all **deny rules**, assignments, account statuses, special actions/resources, and multi-grant combining rules per policy.
- If one grant returns `ALLOW` while a higher-priority explicit deny applies, the "return on first ALLOW" loop **must be replaced** by an engine enforcing precedence. Never use it as a general-purpose PDP.
- `chainIsValid` is an illustrative contract; real code must prevent cycles, enforce depth caps, and verify issuers, parent revocations, scopes, and timestamps.
- Does not guarantee permissions still hold at final commit. Point-of-use PEPs/data guards are still needed.
- `nowMs` comes from a server clock; distributed systems still need drift handling and required consistency.

## 20. TypeScript: Issuing Time-Bound Grants Without Caller Extension

A grant-issuance API must **authenticate the issuer** and enforce bounds. Requests must never assert `approvedBy` or `issuerRole` as authority.

```ts
type GrantRequest = Readonly<{
  subjectId: string;
  action: "grades.review";
  courseId: string;
  durationSeconds: number;
  reasonRef: string;
}>;

const MAX_REVIEW_SECONDS = 8 * 60 * 60;

async function requestTemporaryReviewGrant(
  issuer: VerifiedPrincipal,
  input: GrantRequest,
  deps: IssueGrantDeps
): Promise<{ status: number; grantId?: string }> {
  if (!Number.isSafeInteger(input.durationSeconds) ||
      input.durationSeconds <= 0 ||
      input.durationSeconds > MAX_REVIEW_SECONDS) {
    return { status: 400 };
  }

  const course = await deps.courses.findWithinTenant(
    issuer.activeTenantId, input.courseId
  );
  if (!course) return { status: 404 };

  // grants.create is a distinct privilege, never inferred from
  // the issuer holding grades.review for themselves.
  const decision = await deps.policy.authorizeGrantCreation({
    issuerId: issuer.id,
    subjectId: input.subjectId,
    action: input.action,
    courseId: course.id,
    tenantId: course.tenantId,
    durationSeconds: input.durationSeconds
  });
  if (decision.kind === "DENY") return { status: 403 };
  if (decision.kind !== "ALLOW") return { status: 503 };

  // Clock, expiry, and parent bounds are computed from trusted sources.
  // Repository must re-validate invariants at persistence time.
  const grant = await deps.grants.createWithPolicyBounds({
    issuerId: issuer.id,
    subjectId: input.subjectId,
    action: input.action,
    resourceId: course.id,
    tenantId: course.tenantId,
    maxDurationSeconds: input.durationSeconds,
    parentGrantId: decision.parentGrantId,
    reasonRef: input.reasonRef
  });

  return { status: 201, grantId: grant.id };
}
```

### Key Points to Note

1. HTTP schema must allowlist `subjectId`, `courseId`, `durationSeconds`, `reasonRef` per use case; reject `isAdmin`, `overrideExpiry`, or `skipApproval`.
2. `issuer` comes from server authentication. Tenant selection and grant rights also require authoritative sources.
3. Policy evaluates **grants.create** and issuer–subject–resource relationships.
4. Repository computes `notBefore/expiresAt` from trusted clocks, checks parent bounds, and handles approval-to-write races.
5. Sensitive workflows may require `PENDING_APPROVAL` instead of creating ACTIVE immediately upon request.
6. Example omits auditing/outbox/idempotency, dependency error handling, and approval workflow execution; add these before production.

## 21. SQL: Checking Expiration at Data-Use Time

Suppose `temporary_grants` holds course-scoped grants. Permission predicates can run **inside the same DB operation** when data and grants reside in the same trusted transactional store:

```sql
-- PostgreSQL illustration: subject and tenant come from verified principal.
-- Parameters :actor_id, :tenant_id ... must be supplied by server/PEP.
SELECT g.id, g.score
FROM grades AS g
JOIN temporary_grants AS tg
  ON tg.tenant_id = g.tenant_id
 AND tg.course_id = g.course_id
WHERE g.tenant_id = :verified_tenant_id
  AND g.id = :grade_id
  AND tg.subject_id = :verified_actor_id
  AND tg.action = 'grades.review'
  AND tg.status = 'ACTIVE'
  AND tg.not_before <= CURRENT_TIMESTAMP
  AND CURRENT_TIMESTAMP < tg.expires_at;
```

### Additional Conditions Needed in Real Designs

- Grant table needs constraints: `not_before < expires_at`, scopes, states, and proper foreign keys.
- Queries must factor explicit denies/parents if policy has them; joining one `ACTIVE` grant does not verify all conditions.
- If an actor holds multiple valid grants, joins can produce **duplicate rows**; use `EXISTS`, `DISTINCT`, or semantically exact queries.
- For read-only access, field-level protection and `published`/resource state checks remain necessary.
- Against principals able to set arbitrary session variables or broad DB roles, this SQL alone does not replace IAM/authorization boundaries.

### Conditional Writes

When permitting writes via same-DB grants:

```sql
UPDATE grades AS g
SET score = :next_score,
    version = version + 1
WHERE g.id = :grade_id
  AND g.tenant_id = :verified_tenant_id
  AND g.state = 'DRAFT'
  AND g.version = :expected_version
  AND EXISTS (
    SELECT 1
    FROM temporary_grants AS tg
    WHERE tg.subject_id = :verified_actor_id
      AND tg.action = 'grades.edit'
      AND tg.tenant_id = g.tenant_id
      AND tg.course_id = g.course_id
      AND tg.status = 'ACTIVE'
      AND tg.not_before <= CURRENT_TIMESTAMP
      AND CURRENT_TIMESTAMP < tg.expires_at
  );
```

In PostgreSQL, `CURRENT_TIMESTAMP` evaluates to **transaction start time**, not a continuously ticking clock on every row. If transactions span across `expiresAt` and commit-time validity is strictly required, choose transaction/clock/locking models meeting that requirement (e.g., considering `clock_timestamp()` carefully and grant consistency, without treating one timestamp read as full race protection).

**Crucial:** illustrative queries cover only a subset of policy; they do not automatically enforce parent revocation in external systems, off-DB roles, or policy precedence. Strict expirations across distributed stores require explicit consistency models and acknowledged limits.

## 22. Race Conditions and TOCTOU When Grants Expire Right at Commit

Consider a grade edit:

```text
09:59:58 — API verifies grant is still valid.
09:59:59 — API loads grade, verifies DRAFT.
10:00:00 — grant expires or is revoked.
10:00:01 — API writes score.
```

If policy demands **"no commits after 10:00,"** checking at request start is insufficient.

### Three Questions to Lock Down Before Coding

1. **Authorization time semantics:** must access be valid at request receipt, task start, DB write, or report issuance?
2. **Atomicity:** do expiry, revocation, resource state, and writes share one consistent transaction/source?
3. **Revocation guarantee:** is a final window of seconds/milliseconds acceptable, or are stricter bounds required?

### Common Designs

- **Read/write in one DB:** use predicates/locks/transactions checking grants and resource state at write time; verify isolation levels and timestamp semantics.
- **Policy store and DB separate:** design versioned authorization leases/capabilities and suitable commit checks, or state consistency limits clearly. Never claim "calling PDP right before UPDATE" eliminates cross-system races completely.
- **Long-running operations:** break into checkable steps, cancelling if needed; decide whether tasks approved before expiry may finish after expiry.
- **Idempotency/retries:** retries must re-evaluate conditions, never honoring an unbounded stale `ALLOW`.

### Boundary Comparison

When contracts state `now < expiresAt`, the timestamp **exactly equal to** `expiresAt` is already expired. Tests must exercise this boundary, not just "one hour before / one hour after."

## 23. Clock Skew and Time Synchronization Are Part of the Threat Model

In distributed systems:

- API clocks can lead or lag behind PDP clocks.
- Jobs may be created in one datacenter and executed in another.
- JWT verifiers and issuers may configure different leeway.
- Database timestamps carry different semantics from worker timers.

### When Allowing Clock Tolerance

Many token libraries support **clock tolerance/leeway**. Allowing 60 seconds when checking `exp` can keep tokens accepted past their printed expiry depending on verifier behavior.

That is a **security–availability trade-off**, never turn on large leeway arbitrarily. For business rights that must end strictly at 10:00, establish an authoritative decision clock and expiry rule independent of bearer-token leeway.

### Practical Recommendations

1. Use timezone-explicit timestamps, usually UTC.
2. Monitor drift and synchronize clocks across servers/DBs/PDPs.
3. Use monotonic timers for **intra-process durations** where suitable, never comparing them directly across hosts as UTC timestamps.
4. Set reviewed clock-skew limits matching sensitivity.
5. Test time boundaries via **injected fake clocks** or isolated test environments rather than altering production clocks.
6. When clocks/time sources cannot be trusted, never assume grants remain active.

## 24. Early Revocation: `expiresAt` Is an Upper Bound, Not a Guaranteed Lifetime

Issuers may need to revoke permissions early when:

- The grantee leaves the organization or switches roles.
- Devices/credentials are compromised.
- A class or report moves to a more private state.
- Approval workflows are cancelled.
- A grant was issued with an overly broad scope.

### Three Layers to Examine

**Grant store:** records `REVOKED` state, timestamp, and revoking actor per policy; prevents callers from mutating it.

**Enforcement:** PEPs/PDPs must read that state or rely on caches/versions within defined freshness bounds. Updating the DB while workers honor non-introspected 24-hour JWTs does not achieve immediate revocation.

**Derived capabilities:** child grants, jobs, signed URLs, active streams, or issued tokens may still be alive; define invalidation strategies or explicitly accept remaining windows.

### Cascading Revocation

When revoking a parent grant, specify whether it cascades to all children and jobs. Mechanisms include checking `grantVersion`, revocation epochs, or parent references at point of use; trade-offs vary in consistency and cost.

**Never treat "clicked Revoke" as proof all paths stopped honoring access.** Test against real APIs, workers, caches, and storage.

## 25. Caching Time-Bound Permissions: Cache TTL Must Respect Grant TTL

Caching cuts latency yet easily keeps `ALLOW` alive too long. A key `allowed:teacher-temp` is far too broad; it can reuse decisions across unrelated actions, resources, or tenants.

### Cache Key Ingredients

```text
subjectId
action
resourceId / resource scope
tenant context
policy version
grant ID / version or revocation epoch
additional attributes that genuinely affect the decision
```

With time-bound permissions, **cached `ALLOW` TTL must never exceed the grant's remaining contractual validity**. An upper bound:

\[
\text{cacheTTL} \le \min(
\text{policyMaxTTL},
\text{grantExpiresAt}-\text{now},
\text{attributeFreshnessLimit}
)
\]

This is only a **cache duration cap**; it does not solve early revocation. Invalidation, version checks, event propagation, very short TTLs, or skipping caching for sensitive rights may still be needed.

### Prevent Caches from Extending Lifetimes via Stale Clocks

If a cache holds `ALLOW` under its TTL while the grant already expired in the PDP, the PEP must block using hard expiry or stored verified timestamps. Clarify behavior when cache eviction lags, invalidation fails, or processes restart.

**Safe default:** whenever active grant validity or attribute freshness cannot be proven, sensitive actions must never resolve to ALLOW.

## 26. WebSockets, Streams, and Operations Spanning Across Expiration

A WebSocket may connect at 09:50 with a valid grant and keep receiving gradebook events at 10:30 after the grant expired.

```text
09:50  User subscribes grades.course-42 -> ALLOW.
10:00  Grant expires.
10:30  Server keeps pushing new grades over socket because auth ran only at handshake.
```

Initial socket authentication is insufficient when policy requires **permission per event or throughout the session**.

### Options by Access Pattern

| Usage Path | When to Evaluate Permissions |
| --- | --- |
| Subscribe | When establishing subscription to a specific resource |
| Emitting sensitive events | At event/refresh time or via bounded controlled leases |
| Opening data read streams | Before returning first byte; for long streams, define revalidation/cancellation |
| Multi-hour batch processing | Before job and at appropriate checkpoints/commits |
| Delayed webhook callbacks | Upon delivery, verify job/delegation remains active |
| Pre-signed URL downloads | At capability issuance and per storage check policy at use |

### Implementation Techniques

- Bind subscriptions to `actor`, `action`, `resource`, expiry, and revocation version—not just socket ID.
- Upon expiry, **stop emitting events**, tear down subscriptions, or require re-authorization per policy.
- When roles/assignments change, use event invalidation or bounded revalidation.
- Never let an authenticated socket rely on unbounded cached `ALLOW`.
- Never use browser-side timers as the final cutoff; the server must enforce.

**Not every stream must cut off at the exact millisecond of expiry.** Choose, verify, and accept a clear semantic model: permission at start vs. permission throughout data receipt.

## 27. OAuth, Consent, and Token Exchange: Bounded Delegation Is Not Copying Bearer Tokens

In integrated systems, one service calls another on a user's behalf. Never forward a user's raw access token across all downstream services with different audiences.

### Clean Separation Model

```text
User / original client:
  authenticated, authorizes business request.

Grants service:
  determines what the user is authorized for, which resource, until when.

Delegation service:
  issues token/capability audience=report-worker,
  action=grades.export, resource=course-42, short lifetime.

Report worker:
  verifies issuer, audience, scope, expiry, revocation policy;
  checks job/resource and workload identity;
  never accepts privileges from tokens intended for learning-api.
```

OAuth and related protocols can support delegated authorization, consent, token exchange, or audience binding depending on the system. Still, **token scopes rarely express full per-object rights**; resource servers must still check relationships and resource policies.

### Consent Differs from Organizational Authority

Users can consent to an app accessing their own data, yet cannot "consent" for someone else or override organization/tenant policies. Similarly, an administrator approving an integration must still constrain actions, resources, lifetimes, and infrastructure privileges.

### Bearer Tokens and Proof-of-Possession

Bearer tokens can be exercised by whoever holds them within verifier-accepted bounds. Some architectures adopt sender-constrained tokens or mTLS/DPoP-style proof-of-possession to curb token reuse elsewhere; these **do not replace** scope/expiry/business authorization. Choose based on threat model and client capabilities, never embedding private keys inside tokens.

## 28. Time-Bound Privileges at IAM, Database, and Storage Layers

The app may deny requests once a grant expires, yet if a worker still holds broad DB or cloud IAM roles, another code path can skip the PEP.

### Defense in Depth

| Layer | Control | Limitations |
| --- | --- | --- |
| Application PEP/PDP | Grant expiry, parent, resource/action/tenant | Bypassable if alternate APIs/raw DB paths stay open |
| Workload identity | Only designated services may call APIs | Does not prove end-user authority |
| Short-lived infrastructure credentials | Credentials with TTL and rotation | Does not replace business policy; TTL is not object scope |
| DB grants/RLS | Restricts operations, rows/tenants per model | DB admin/`BYPASSRLS` or self-set context can skip some policies |
| Object storage IAM | Private objects, permitted actions/prefixes | Issued signed URLs may stay active |
| Queue ACLs | Restricts producers/consumers | Source-valid messages may still be stale or out-of-job-scope |
| Audit/monitoring | Detects lingering rights, expired grant probes | Does not substitute for enforcement |

### Temporary Admin Accounts

When cloud/IAM offers time-bounded sessions or roles, avoid issuing long-lived credentials just to simulate JIT. Still examine **who can mint new credentials**, maximum durations, permission boundaries, session revocation, and effective workload privileges.

An IAM session staying valid for a few minutes after org roles are removed must appear in the contract—never claim "removing the role instantly kills the session" if the platform does not guarantee it.

## 29. Fail-Secure Behavior and Failures in Grant Systems

| Failure | Dangerous Fallback | Sound Design Behavior |
| --- | --- | --- |
| Grant store timeout | Trust client-sent `isActive=true` | UNAVAILABLE, disallow sensitive operations |
| PDP unresponsive | Use cached ALLOW indefinitely | Use only freshness/TTL-compliant mechanisms; otherwise deny/defer |
| Untrusted clock | Assume permission is unexpired | Never extend deadlines; handle time-source outage |
| Token expired | Auto-extend `exp` at API | Require valid refresh/reauthorization mechanism |
| Parent grant revoked | Keep child active waiting for cron cleanup | Check parent/revocation version per policy |
| Grantor leaves org | Child rights become permanent by default | Enforce approved dependent or independent model |
| Worker runs late | Ignore `expiresAt` since job was created on time | Revalidate or enforce bounded delegation per contract |
| Storage signer fails | Return public bucket URL | Export nothing outside permissions |
| Cache unavailable | Skip authorization to lower latency | Query authoritative source or deny/defer |
| Revocation event lost | Trust stale cache state forever | Bounded TTL and detection/invalidation fallback |
| Renewal request fails | Keep old rights active indefinitely | Expire per contract; zero implicit extensions |
| Grant partially saved pre-approval | Treat PENDING as ACTIVE | Active only once conditions/approvals complete |

**`DENY` and `UNAVAILABLE` can return different error codes and retry semantics**, yet neither may turn into `ALLOW` for sensitive actions. Returning `403`, `404`, `409`, or `503` depends on contract; HTTP status never substitutes for proof of **zero side effects**.

## 30. Auditing, Observability, and Proving Time Bounds Are Enforced

Showing "Grant expired" in the UI does not prove enforcement. Gather evidence at points of use:

### Audit Events May Contain

```json
{
  "eventType": "authorization.decision",
  "principalRef": "teacher-temp",
  "action": "grades.review",
  "resourceRef": "course-42",
  "grantRef": "grant-1842",
  "grantVersion": 3,
  "decision": "DENY",
  "reasonCode": "GRANT_EXPIRED",
  "policyVersion": "grades-review-v4",
  "correlationId": "req-802"
}
```

Fields are illustrative; production formats must follow data classification, audit policies, log read controls, and retention rules. Never log tokens, cookies, private keys, full student records, or unnecessary sensitive details.

### Useful Metrics

- Grants issued, renewed, expired, and revoked by action/owner.
- API calls attempted with expired, not-yet-active, wrong-scope, or revoked grants.
- Propagation lag from `revoke` until all PEPs/workers stop accepting per SLA.
- Queued jobs whose authorization is nearing expiration.
- PDP/grant store error rates, stale cache hits, or policy version mismatches.
- Pre-signed URLs/capabilities still active past source grant if disallowed by policy.
- JIT/break-glass uses exceeding TTL or lacking approvals.

### Auditing Grant Issuance Events

Log relevant details on **issuer, approver, subject, action, resource, rationale, timestamps, and renewals/revocations**. For elevated rights, trace both who granted access and what the recipient did with it.

Never use audit logs to store credentials; logs must be protected and tamper-resistant per compliance models.

## 31. Time-Bound Authorization Test Matrix

| ID | Scenario | Expected | Evidence |
| --- | --- | --- | --- |
| TB-01 | Right subject/action/course/tenant, within window, ACTIVE | ALLOW | Executes within scope |
| TB-02 | `now = notBefore - 1ms` | DENY | No read/write |
| TB-03 | `now = notBefore` | May ALLOW if other conditions hold | Start-boundary check |
| TB-04 | `now = expiresAt - 1ms` | May ALLOW | Last moment before expiry |
| TB-05 | `now = expiresAt` | DENY | Zero side effects |
| TB-06 | `now = expiresAt + 1ms` | DENY | Zero side effects |
| TB-07 | Grant missing/invalid `expiresAt` | DENY or reject grant per contract | No unbounded grant |
| TB-08 | Client sends pre-expiry `now` | Does not alter PDP clock | Server-clock test |
| TB-09 | Caller edits `expiresAt` via profile API | Does not extend rights | DB grant unchanged |
| TB-10 | Grant REVOKED before expiry | DENY per contract | Post-revocation test |
| TB-11 | Parent revoked while child unexpired | Follows dependency policy, no excess rights | Effective child/job decision |
| TB-12 | Child expiry exceeds parent | Rejected or clamped transparently per policy | Stored grant properly bounded |
| TB-13 | Child action/resource broader than parent | DENY at issuance | No grant created |
| TB-14 | Issuer allowed to use but not delegate | DENY `grants.create` | No grant created |
| TB-15 | Body sets `force=true`/`isAdmin=true` | Elevates zero privileges | Request/runtime checks |
| TB-16 | Valid grant, wrong subject | DENY | Resource not exposed |
| TB-17 | Valid subject, real resource in other tenant | DENY | Multi-tenant fixture |
| TB-18 | Valid grant, `grades.export` vs. `grades.review` | DENY | No report generated |
| TB-19 | Unexpired token, expired grant | DENY if grant required | PDP/resource server |
| TB-20 | Refresh token after grant expiry | Does not revive expired grant | Token/grant state |
| TB-21 | Signed URL TTL exceeds source grant against policy | Disallowed beyond bound | URL expiry |
| TB-22 | User revoked after receiving URL | Matches published SLA/TTL behavior | Storage access test |
| TB-23 | Job created before expiry, runs after expiry | Matches chosen revalidation/delegation model | Worker + report state |
| TB-24 | Cancelled job or replayed message | Does not execute against policy | Idempotency/job state |
| TB-25 | WebSocket subscribed before expiry | Stops receiving data past allowed validity | Stream event test |
| TB-26 | PDP/grant store failure | UNAVAILABLE, never ALLOW | Fault injection |
| TB-27 | Cache holds ALLOW past expiry | Blocks new actions | Cache integration |
| TB-28 | Delayed revocation invalidation | Within defined SLA; never exceeds commitment | Lag/freshness test |
| TB-29 | Clock skew between API/PDP | Obeys clock policy contract | Controlled-time test |
| TB-30 | Permission expires between check and DB UPDATE | No commit violating chosen contract | Concurrency test |
| TB-31 | New policy lowers max TTL | Rejects grants exceeding current max | Version/migration test |
| TB-32 | Denied operation still emits queue event | Zero side effects permitted | Before/after DB/queue |
| TB-33 | JIT grant requires independent approver | Blocks self-approval against policy | Approval workflow |
| TB-34 | Legacy API/CLI uses expired grant | Cannot bypass via alternate entry point | Integration/DB grants |
| TB-35 | Workload has mTLS yet job expired | Does not export data | Service + business PEP |
| TB-36 | Client holds valid scoped grant on locked resource | Policy/resource state checked | Locked state stays unmodified |

### Interpreting Results Properly

- Boundary tests must use **the PDP's exact clock source** or an injected trusted fake clock; never manipulate production time.
- Cross-tenant negative tests must use real resources; never infer safety from nonexistent IDs.
- Worker tests must verify **the worker actually received and processed/rejected the job** before concluding.
- Pre-signed URL tests must hit real storage or an equivalent emulator; a mock returning `403` does not prove issued URLs are blocked.
- Concurrency tests must reproduce the race and inspect commits/side effects, not only HTTP responses.
- A positive baseline for authorized users is mandatory; tests all failing because a service is down do not prove time-bound authorization.

## 32. Jest/Vitest: Testing Exact Expiration and Revocation Boundaries

These helpers are **integration test pseudocode** requiring codebase implementation. Never use real user data or live credentials.

```ts
describe("Time-bound authorization", () => {
  let fx: TemporaryGrantFixture;

  beforeEach(async () => {
    fx = await createTemporaryGrantFixture({
      tenantIds: ["school-a", "school-b"],
      useControllableServerClock: true,
      captureSideEffects: true
    });
  });

  afterEach(async () => {
    await fx.cleanup();
  });

  it("allows exact scope while grant is active", async () => {
    const grant = await fx.createReviewGrant({
      subject: fx.temporaryTeacherA,
      course: fx.courseA,
      notBeforeMs: 1000,
      expiresAtMs: 9000
    });
    fx.clock.setTime(2000);

    const result = await fx.gradesApi.as(fx.temporaryTeacherA)
      .reviewCourse(fx.courseA.id);

    expect(result.status).toBe(200);
    expect(result.usedGrantId).toBe(grant.id);
  });

  it("has no permission at exact expiresAt", async () => {
    await fx.createReviewGrant({
      subject: fx.temporaryTeacherA,
      course: fx.courseA,
      notBeforeMs: 1000,
      expiresAtMs: 9000
    });
    fx.clock.setTime(9000);
    const before = await fx.sideEffects.snapshot();

    const result = await fx.gradesApi.as(fx.temporaryTeacherA)
      .reviewCourse(fx.courseA.id);

    expect([403, 404]).toContain(result.status);
    expect(await fx.sideEffects.snapshot()).toEqual(before);
  });

  it("early revocation blocks subsequent requests", async () => {
    const grant = await fx.createReviewGrant({
      subject: fx.temporaryTeacherA,
      course: fx.courseA,
      notBeforeMs: 1000,
      expiresAtMs: 9000
    });
    fx.clock.setTime(2000);
    await fx.adminRevoke(grant.id);
    await fx.awaitRevocationPropagationWithinContract();

    const result = await fx.gradesApi.as(fx.temporaryTeacherA)
      .reviewCourse(fx.courseA.id);
    expect([403, 404]).toContain(result.status);
  });

  it("unexpired token does not revive expired grant", async () => {
    await fx.createReviewGrant({
      subject: fx.temporaryTeacherA,
      course: fx.courseA,
      notBeforeMs: 1000,
      expiresAtMs: 9000
    });
    const token = await fx.issueTestAccessToken({
      subject: fx.temporaryTeacherA,
      expiresAtMs: 30000
    });
    fx.clock.setTime(10000);

    const result = await fx.gradesApi.withToken(token)
      .reviewCourse(fx.courseA.id);
    expect([403, 404]).toContain(result.status);
  });

  it("worker does not export once job expires", async () => {
    const job = await fx.createExportJob({
      requestedBy: fx.temporaryTeacherA,
      course: fx.courseA,
      mode: "REVALIDATE_AT_EXECUTION",
      expiresAtMs: 9000
    });
    fx.clock.setTime(9000);
    const before = await fx.reports.snapshot();

    await fx.queue.publish({ jobId: job.id, eventId: "event-1" });
    await fx.worker.waitForDecision(job.id);

    expect(await fx.reports.snapshot()).toEqual(before);
  });

  it("PDP error grants no access and emits no report", async () => {
    fx.policy.simulateUnavailable();
    const before = await fx.sideEffects.snapshot();

    const result = await fx.gradesApi.as(fx.temporaryTeacherA)
      .requestExport(fx.courseA.id);
    expect(result.status).toBe(503);
    expect(await fx.sideEffects.snapshot()).toEqual(before);
  });
});
```

### Limits of the Illustrative Suite

Timestamps `1000` and `9000` are synthetic test times. Fixtures must control the exact time source read by use cases/PDPs, not just browser clocks. Add real DB transaction, JWT validation, and storage signed URL tests matching your architecture.

If tests involve permission caches or asynchronous revocation, configure **explicit SLAs/TTLs** and confirm receivers processed updates. Never treat a network error as proof of expiry or revocation.

## 33. Case Study: One-Week Delegation for a Visiting Lecturer

### 33.1. Context

School A grants visiting lecturer T access to review submissions for one class for seven days. T may **read submissions and write feedback**, without altering published grades, assigning roles, or viewing other classes.

The platform includes web/APIs, a grading worker, queues, an export service, permission caching, and report storage. Staff issue grants via an admin console.

### 33.2. Initial Design

```text
Admin UI:
  Writes role=reviewer, expiresAt=2027-01-15.

Grades API:
  Checks only role=reviewer, omits expiresAt.

Export API:
  Trusts roles[] in a JWT issued once for 24 hours.

Queue:
  Stores approved=true and tenantId from request.

Worker:
  Uses admin DB role, skips checking grant at execution time.

Download:
  Issues 30-day signed URLs even when grant has one hour left.

Cache:
  ALLOW cached with fixed 24-hour TTL.
```

### 33.3. Risks

| Risk | Cause | Impact |
| --- | --- | --- |
| R1: Permissions never end | API ignores `expiresAt` | T keeps reading/editing past deadline |
| R2: Token extends grant | API checks only JWT `exp` | Access persists after grant expires |
| R3: Wrong resource/tenant | Job uses self-asserted scope | Access outside permitted class/school |
| R4: Worker skips check at t2 | Queue bypasses HTTP PEP | Data exported after expiration |
| R5: Overlong download capability | 30-day signed URL | Continued downloads after losing rights |
| R6: Stale cache | ALLOW TTL exceeds grant | Access granted past expiry/revocation |
| R7: Unbounded parent delegation | Grantee invites others | Rights spread beyond scope/time |
| R8: Overbroad DB role | Worker holds DB admin | Bypasses use-case logic |
| R9: Delayed cleanup | Waiting for cron to flip status | Access not cut off at exact boundary |
| R10: Clock drift | API/PDP clocks skewed | Grants can outlive contractual window |

### 33.4. Redesign

1. **Grant store:** holds subject/issuer/action/resource/tenant/`notBefore`/`expiresAt`/status/version with constraints and audits.
2. **Issuance PEP:** checks `grants.create`, prevents broader self-issuance, requires policy-compliant approval.
3. **Grades API PEP:** verifies grant by resource/time/revocation, separating `grades.review` from `grades.publish`.
4. **Export API:** if T may export partial data, grant `grades.export` explicitly; never infer solely from `review`.
5. **Job store:** persists authoritative scope and authorization mode; queue carries only reference.
6. **Worker:** holds dedicated workload identity, verifies job and point-in-time validity; never trusts `approved=true` in messages.
7. **Download PEP:** checks action/report and issues capabilities bounded within allowed duration; for rapid revocation, use online PEP-proxied downloads.
8. **Cache:** never let ALLOW outlive grant; enforce invalidation/revocation versions per SLA.
9. **Data layer:** grants/IAM/RLS/conditional queries limit bypass paths; never use DB admin in ordinary workers.
10. **Observability:** monitor expired/revoked grant attempts, delayed jobs, and still-valid signed URLs.

### 33.5. New Decision Flow

```mermaid
flowchart TD
    REQUEST["T requests review/export"] --> AUTHN["Authenticate subject"]
    AUTHN --> RES["Load resource/tenant/state"]
    RES --> POLICY["PDP: action+resource+scope+time+revocation"]
    POLICY --> DEC{"Decision"}
    DEC -->|"ALLOW"| EXEC["PEP: execute bounded action"]
    DEC -->|"DENY"| STOP["No read/write"]
    DEC -->|"UNAVAILABLE"| STOP
    EXEC --> DB[("Scoped DB / private storage")]
    EXEC --> JOB["If async: scoped + expiring job"]
    JOB --> WORK["Worker PEP evaluates per mode"]
    WORK --> POLICY
```

### 33.6. A Business Decision That Must Be Clarified

Suppose T requests a report export at 09:55 and the grant expires at 10:00. The worker picks up the job at 10:05.

**Option A:** business requires rights to remain active when the worker starts → job is rejected/cancelled or requires a fresh grant.

**Option B:** business allows issuing a bounded export capability until 10:10, approved at 09:55 → worker may export within that scope and window; the capability has its own provenance and policy, rather than ignoring expiration.

Both can be reasonable depending on business needs, yet **must be decided upfront** and tested against the contract rather than letting the worker guess.

### 33.7. Residual Risks and Trade-Offs

Point-of-use checks add queries/latency and depend on PDP/grant-store availability. Short-lived tokens increase refresh traffic; rapid revocation complicates caching. Issued signed URLs may have an active window, and distributed privilege–data transactions struggle to guarantee millisecond-exact cutoffs.

In return, the organization can answer **which permissions exist, when each ends, who granted it, who used it, and which paths retain access post-revocation**. Document residual risks rather than masking them under a "temporary" label.

## 34. Sample ADR: Time-Bound Authorization for Sensitive Privileges

```text
ADR ID: AUTHZ-009
Title: Time-bound delegation for classes and reports

Context:
  Temporary teachers, JIT support, export jobs, and signed URLs.

Assets:
  Grades, submissions, reports, role assignments, tenant data.

Threats:
  Overbroad grants, ignored expiry, stale ALLOW, wrong-tenant,
  token refresh extending authority, delayed jobs, URL leakage.

Decision:
  - Grant: issuer, subject, action, resource, tenant,
    notBefore, expiresAt, state, parent, version.
  - Issuance PEP checks grants.create and policy TTL/scope.
  - Explicit DENY/REVOKED and parent dependency per policy.
  - Resource PEP checks grant + policy at point of use.
  - Never trust client-supplied time/role/tenant.
  - No grant without expiry for this privilege class.
  - Bind token/capability audience/scope/expiry properly.
  - Workers use an approved authorizationMode.
  - Downloads protect reports and capability TTLs.
  - DB/IAM/storage constrain effective privileges.

Time semantics:
  - UTC, [notBefore, expiresAt).
  - Define validity at request/commit/stream/job.
  - Sync server clocks, explicit clock-skew policy.

Revocation:
  - Authoritative grant store, events/invalidation/TTLs.
  - Termination SLA across all PEPs.
  - Rules for revoking child grants, jobs, and URLs defined.

Failure:
  - PDP, grant store, time-source errors -> grant zero rights.
  - Never use unbounded cached ALLOW or admin fallbacks.

Verification:
  - Positive/negative tests by subject/action/resource/tenant.
  - Boundary tests on nbf/exp, revoke, parent, TTL, refresh tokens.
  - Delayed jobs, WebSockets, URLs, caches, DB TOCTOU.
  - Measure side effects and revocation latency at runtime.

Trade-offs:
  - Policy-store availability, latency, token/cache distribution,
    transactional consistency, and signed URL lifetimes.

Residual risks:
  - Clock drift within accepted window.
  - Issued tokens or URLs usable until TTL expires.
  - Policy bugs, compromised admins, or DB bypasses.

Owners/review triggers:
  Business owner, Security, Backend, Platform.
  Changing grant types, max TTLs, policies, jobs, revocation SLAs,
  token issuers, storage URLs, or trust boundaries.
```

## 35. Pre-Rollout Implementation Checklist for Temporary Privileges

1. **Identify assets and actions:** view, comment, edit, publish, export, download, grant privileges.
2. **Assign policy owners** and who may request/approve/issue grants.
3. **Define grant schema:** subject, issuer, action, resource, tenant, nbf, exp, status, parent, version.
4. **Establish time source** and timezone/clock-drift handling.
5. **Set max TTLs and scope bounds** by sensitivity.
6. **Design issuance/re-delegation:** never exceed issuer or parent rights per policy.
7. **Design revocation:** state, cascading, cache invalidation, tokens/jobs/URLs, and SLA.
8. **Place PEPs** at REST, GraphQL, workers, streams, downloads, and every path to assets.
9. **Define evaluation timing:** request, execute, commit, read/stream, and capability issuance.
10. **Design consistency** when expiry/revocation races with DB writes.
11. **Restrict runtime credentials:** scoped DB grants, IAM, queue ACLs, and storage.
12. **Select observability:** audit grant lifecycle, decision reasons, revocation latency.
13. **Write positive/negative/fault tests**, especially time boundaries, parents, and async paths.
14. **Run runtime validation** using real identities, tokens, storage, and networks.
15. **Review ADR and residual risks**, bounding any exceptions or grace periods.

## 36. Practical Exercise: Seven-Day Grading Review Delegation

A multi-tenant system has visiting lecturer T in School-A. An admin issues `grades.review` for `course-A1` from `2027-02-01T00:00:00Z` to `2027-02-08T00:00:00Z`. T may read submissions and write feedback, without modifying published grades, exporting student rosters, or granting permissions.

Current state:

```text
Web API:
  checks role=reviewer yet ignores expiresAt.

JWT:
  exp=2027-02-09; refresh endpoint keeps issuing review scope.

Worker:
  receives {courseId, tenantId, approved=true};
  generates reports even when picked up after Feb 8.

Signed URL:
  grants report download for 14 days.

PDP:
  caches ALLOW for 24 hours without invalidation on revocation.

Database:
  worker holds SELECT role across all tenants.
```

### Questions

1. Identify **at least eight bugs or risks** involving time, scope, authority, and bypass paths.
2. Define the complete grant and validity predicate `[notBefore, expiresAt)`.
3. Design PEPs for the review API, worker, and download; distinguish actions at each point.
4. Propose how to issue a derived grant if T needs to call an assistant tool for 20 minutes.
5. Choose a model for jobs executing after T's rights expire and justify it.
6. Design revocation at 15:00 on Feb 04 with a clear SLA; address caches, tokens, URLs, and jobs.
7. Write **two positive tests and ten negative/fault tests** along with side effects to measure.
8. Explain the trade-off if permissions must stop at commit time when the grant store lives in another DB.

### Reference Solution Guidance

**Risks:** API drops expiry; JWT outlives grant; refresh re-issues scope; worker trusts self-asserted context; jobs run past expiry; signed URL outlives grant; stale ALLOW cache; revocation lacks propagation; overbroad DB role; missing separate `export` action; message tenant can be spoofed.

**Grant:** subject=T, issuer=authorized admin, action=`grades.review`, resource=`course-A1`, tenant=School-A, nbf/exp above, status ACTIVE, revocation/version, and rationale. All PEPs verify identity, tenant/resource, time, and policy; at `2027-02-08T00:00:00Z`, access must expire.

**Derived grant:** the assistant tool receives only actions/resources within the delegated subset, exact audience, and `expiresAt` no later than the parent; if T lacks delegation rights, require a separate valid issuer/approver.

**Worker:** if business demands revalidation at execution, late jobs are denied. With independent bounded delegation, persist dedicated capability/scope/TTL/approval and choose evaluation points. **Never infer permission from `approved=true`**.

**Revocation:** authoritatively record REVOKED, emit invalidation/version bump, force PEPs/workers/caches to stop accepting within SLA; determine how to stop signed URLs and open connections. If URLs cannot be revoked immediately, document the limit and use an online-PEP download path for sensitive data.

**Positive tests:** T reviews the right class within window; authorized admin issues `grants.create` within allowed TTL. **Negative/fault tests:** before nbf; exact exp; after exp; T tries School-B course; T requests `grades.export`; T self-extends `expiresAt`; unexpired JWT with expired grant; child TTL exceeds parent; revoke then stale cache; PDP timeout; worker arrives past expiry; out-of-scope report download; signed URL exceeds bounds. Denied cases must confirm zero unauthorized feedback, grade edits, jobs, reports, or files.

**Separate DB:** requiring "permission active at commit" needs an enforceable consistency model; calling PDP first and writing to another DB does not eliminate races alone. Consider co-located transactions if supported, version-checked bounded leases within approved limits, or workflows avoiding irreversible post-expiry commits.

## 37. Common Misconceptions

**"A grant with `expiresAt` expires automatically."** Not if PEPs omit checking it or rely solely on a cron job flipping status.

**"The JWT hasn't expired, so the user still has access."** Token lifetime and resource permissions are distinct conditions.

**"Refresh tokens let users renew any delegated grant."** Refreshing credentials is not an authorized `grants.renew` action.

**"A five-minute TTL makes up for tenant-wide admin scope."** Five minutes still allows massive damage; restrict action/resource/audience.

**"Expiration means deleting the grant record."** Expiry can be enforced at evaluation time; keeping metadata/audits per retention policy aids traceability, while cleanup is separate.

**"The right expiration date in the UI proves the backend blocks it."** Users can call APIs/workers directly or retain signed URLs.

**"Anyone permitted to use a privilege can automatically grant it to others."** Delegation/issuance is typically a separate policy-gated action.

**"Child grants have their own TTL, so parent expiration doesn't matter."** Depends on model: when children depend on parents, they must not outlive or exceed parent authority.

**"Revoking a grant in the DB invalidates all tokens/URLs instantly."** Self-contained tokens, caches, and issued capabilities may stay valid under active mechanisms.

**"A worker job created before expiry always runs after expiry."** Pick revalidation, bounded delegation, or approved snapshots explicitly and test that exact model.

**"Checking permissions once at request start is enough."** If permissions/resources change before commit or streams run long, analyze TOCTOU and point-of-use semantics.

**"`CURRENT_TIMESTAMP` in SQL evaluates per statement/commit in every DB."** Semantics depend on DBMS and function; verify transaction behavior.

**"Larger clock-skew tolerance always helps reliability."** Leeway widens credential acceptance windows; tune based on sensitivity.

**"Pre-signed URLs are secret, so issuance needs no checks."** Check resource/action before issuing URLs and constrain issued capabilities.

**"With mTLS, delegated jobs can read every course."** mTLS authenticates workloads; it does not replace user/job/resource policies.

**"A test returning `403` is enough."** Side effects might already have fired; check DB, jobs, queues, streams, and storage.

## 38. Time-Bound Authorization Review Checklist

- [ ] Are grants, credentials, sessions, capabilities, and job authorizations distinguished?
- [ ] Does every temporary privilege specify purpose, owner, action, resource, and tenant?
- [ ] Do `subjectId`, `issuerId`, `notBefore`, `expiresAt`, and status/version come from authoritative sources?
- [ ] Are `notBefore < expiresAt` and policy-defined max TTLs enforced?
- [ ] Do missing/invalid expirations never turn into infinite permissions?
- [ ] Are timestamps stored with explicit time zones using a trusted server clock?
- [ ] Is behavior at `now = expiresAt` defined and tested?
- [ ] Are clock skew/leeway and permission termination SLAs evaluated?
- [ ] Are callers barred from altering actor, issuer, action, tenant, `now`, or expiry?
- [ ] Are `grants.create` and `grants.renew` protected by PEPs as sensitive actions?
- [ ] Is the grantor verified to hold delegation rights for that action/resource/tenant?
- [ ] Are child grants prevented from exceeding parent scope/TTL when policy requires?
- [ ] Are delegation depth, cycles, and parent revocation controlled?
- [ ] Do approvals/JIT/break-glass carry rationale, owners, separation of duties, and audits?
- [ ] Does every API/PEP verify subject–action–resource–context alongside grant time/state?
- [ ] Are tokens verified for issuer/audience/scope/expiry without substituting for object authz?
- [ ] Are refresh tokens/sessions barred from extending grant lifetimes?
- [ ] Is validity defined for request, worker execution, commit, stream, and download?
- [ ] Does the job store track scope/authorization mode without trusting queues as authority?
- [ ] Do workers refuse trusting ungrounded `approved=true` or message-supplied tenants?
- [ ] Are signed URLs/capabilities scoped to action/object/audience/TTL matching source grants per policy?
- [ ] Is URL revocation handled or its remaining risk window explicitly acknowledged?
- [ ] Do WebSockets/long streams have refresh/termination policies upon expiry?
- [ ] Are ALLOW caches bounded within grant expiry with scoped keys and revocation/freshness policies?
- [ ] Does early revocation have real propagation/SLAs and tests?
- [ ] Is TOCTOU analyzed between policy checks and DB/storage side effects?
- [ ] Are DB conditional updates, transactions, and clock semantics verified?
- [ ] Do workload DB/IAM/queue/storage roles follow least privilege?
- [ ] Do PDP/grant-store/time-source errors produce zero `ALLOW`s or admin fallbacks?
- [ ] Do negative tests cover nbf/exp boundaries, wrong subject/action/resource/tenant, revocations, parents, workers, and caches?
- [ ] Does a real positive baseline run with valid grants and real resources?
- [ ] Do denied cases inspect DB/jobs/queues/reports/streams/storage before and after?
- [ ] Are grant creation/renewal/revocation and decision outcomes audited per data policy?
- [ ] Does an ADR record time semantics, revocation SLAs, trade-offs, and residual risks?
- [ ] Do changes to TTLs, token issuers, job modes, signed URLs, or new PEPs trigger reviews?

## 39. Key Takeaways

**Time-bound authorization** works only when expiration is **an enforced condition**, not a UI display label. Every grant needs explicit grantor/grantee identities, action, resource, tenant, `notBefore`, `expiresAt`, revocation state, and managed delegation links. PEPs/PDPs must evaluate **exact actor–action–resource–context at point of use per contract**, never trusting client clocks or equating unexpired JWTs with active business rights. Derived grants, jobs, WebSockets, and pre-signed URLs must constrain scope, audience, TTL, and revocation; DB/IAM/storage provide defense in depth. The hard parts lie in **expiry boundaries, clock skew, revocation latency, and TOCTOU**. Strong designs specify clear time semantics, fail securely, and provide **runtime test evidence proving expired or revoked grants can no longer read, write, or export data unauthorizedly**.
