# Safe State Under Failure

> **Chapter:** Fail secure  
> **Module:** `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`  
> **Scope:** Designing systems to preserve security properties when components, connections, or verification steps fail. This lesson applies least privilege, secure defaults, defense in depth, trust boundary identification, and evaluating architectural decisions **before deployment**.

## 1. What is a "safe state"?

When a system encounters a failure, there are not just two outcomes: "works" and "does not work." A system can also continue operating in a way that **violates security policy**: granting access to unverified users, publishing uninspected data, recording incomplete transactions, or honoring revoked permissions. These failures are especially dangerous because they can surface when services are under heavy load, dependencies are disrupted, or data traverses multiple components.

The **fail securely** principle (handling errors in a protective direction) requires that when an operation cannot be completed properly, the system must transition into or remain in a **determinable state that still upholds security invariants**. It does not mean every failure must shut down the entire system. A safe state depends on **the protected asset, actor, operation, and consequences**.

Examples:

- Unable to determine whether the caller has permission to view a profile → **do not return profile contents**; return an appropriate error and allow retrying once the dependency recovers.
- An uploaded file has not completed security scanning → **keep the file quarantined**, do not release it to other users yet.
- A permission-change transaction fails after several steps have already executed → **do not report success**; a mechanism is needed to ensure consistent state or transition into a pending-reconciliation state.
- A content recommendation system fails → recommendations can be omitted while still rendering core functionality if doing so does not expose data.

The core requirement is **never allowing a failure to introduce new permissions or access paths that are normally forbidden**.

### Learning objectives

After this lesson, learners can:

1. Define the safe state for a feature based on assets, rules, and trust boundaries.
2. Distinguish `allow`, `deny`, `unknown`, and `error` in authorization decisions.
3. Design state transitions for timeouts, missing configuration, invalid data, dependency errors, and incomplete operations.
4. Apply mechanisms such as default deny, quarantine, timeouts, bounded retries, atomic transactions, idempotency, and well-placed error observability.
5. Specify verification criteria to uncover "fails-yet-permits" paths before deployment.

## 2. Safe states must tie to security invariants

A **security invariant** is a condition the system must always keep true across every valid path, even under failure. There is no universal list of invariants that applies identically to every system: they must be derived from business logic, policies, and threat modeling.

| Asset or feature | Invariant to uphold | Appropriate state when unverifiable |
|---|---|---|
| Private user profile | Only someone authorized for that **specific profile** may read it | Deny read; do not return content, including unqualified cached copies |
| File pending inspection | Files failing to meet criteria must not become public | Keep in quarantine zone and unreleased state |
| Administrative permission change | Only authorized and consistently recorded operations take effect | Block or hold the request for handling; do not silently treat as success |
| Payment processing | Do not record "paid" without a trustworthy result | `PENDING/UNKNOWN` state, reconcile before deciding |
| Decryption keys for sensitive data | Do not grant decryption without valid access proof | Deny decryption operation, log incident, and recover dependency |
| Public content | Content designed to be public may still be served from valid stored copies | Approved cached/stored copy may be used if it carries no private data |

For an operation protecting confidentiality, the safe state is typically **non-disclosure**. For state-modifying operations, the safe state usually also requires **producing no half-baked or indeterminate results**. For systems with physical impact, design must also weigh human safety: emergency exit doors, for instance, may need to unlock during a power loss to ensure evacuation. Therefore, do not turn "fail secure" into a mechanical rule of "lock everything on every error."

### 2.1. Distinguishing fail secure, fail closed, fail open, and fail safe

| Term | Meaning in architectural decisions | Notes |
|---|---|---|
| **Fail secure** | Preserves defined security objectives when part of a system fails | An overarching goal, dependent on feature and risk |
| **Fail closed** | When allowing conditions cannot be verified, prevents the operation from executing | Typically appropriate for data access and sensitive operations |
| **Fail open** | When a control fails, allows the operation to continue | Can create vulnerabilities if applied to permission or authentication checks |
| **Fail safe** | On failure, prioritizes a state reducing harm to humans or physical property | In some contexts, may lead to behavior different from fail closed |

A single system may simultaneously require **fail closed** for reading profiles and **continued serving** of a public status page. Decisions are made per flow and per asset; avoid blanket policies like "on error return `200 OK`" or "on error halt everything."

## 3. Classifying failures to choose target states

Design must examine failures wherever a verification result or state change could become untrustworthy. The table below lists typical scenarios:

| Failure category | Examples | Risk if mishandled | Architectural response to consider |
|---|---|---|---|
| **Missing information** | Missing policy, tenant, owner, or mandatory configuration | Overly broad defaults, data mixing | Reject sensitive operations; surface clear configuration errors |
| **Indeterminate result** | Authorization service times out or returns incomplete data | Converting `unknown` into `allow` | Block actions requiring authorization; enforce timeouts and alerts |
| **Invalid data** | Bad token signature, invalid payload schema, file exceeds limits | Skipping checks or interpreting untrusted data | Reject early; do not move data into trusted zones |
| **Dependency failure** | KMS, data store, queue, or content scanner unavailable | Unverified access; lost evidence; premature release | Hold/quarantine/reject state depending on invariant |
| **Partially completed operation** | File written but metadata not updated; command sent with unknown result | False success report, data becomes public | Atomic transactions or reconcilable intermediate state |
| **Overload or abuse** | Queue full, many invalid requests, resource exhaustion | Dropping checks to "maintain performance" | Limit resources, return controlled errors, keep mandatory protection paths |
| **Deployment or operational error** | Policy deleted, schema version mismatch, clock skew | Applying stale conditions or accepting expired evidence | Reject when basis is insufficient; alert and restore config |

Common thread: a **successful verification result** is evidence to permit. The absence of a result is not evidence. For instance, `null`, timeouts, exceptions, or malformed responses from a policy service must never be automatically interpreted as `allow`.

## 4. Designing authorization decisions: four distinct states

Consider an API for reading project data. The caller must be authenticated and authorized to read the exact requested project. The policy service may return:

- `ALLOW`: Sufficient evidence exists to grant permission in the current context.
- `DENY`: Policy explicitly evaluates to not permitted.
- `UNKNOWN`: Insufficient information to decide (e.g., missing subject or resource attributes).
- `ERROR`: Unable to perform the check (timeout, unreachable, invalid response payload).

Only a **valid `ALLOW` state** permits executing the operation; the other three states **do not provide the resource**. However, the API may need to distinguish error codes and operational signals so users do not confuse a system outage with a permission denial.

```mermaid
flowchart TD
    A["Document read request"] --> B["Authenticate caller"]
    B -->|Failed| C["Reject / do not return document"]
    B -->|Succeeded| D["Check permission by user + document + action"]
    D -->|Valid ALLOW| E["Read and return permitted document"]
    D -->|DENY| F["Deny access"]
    D -->|UNKNOWN| G["Do not return document; record missing condition"]
    D -->|ERROR / timeout| H["Do not return document; report error and alert"]
```

Pseudocode example at the **authorization boundary**:

```text
function readDocument(request):
    identity = verifyIdentity(request.credentials)
    if identity is not VERIFIED:
        return rejectWithoutData()

    document = lookupDocumentMetadata(request.documentId)
    if document is MISSING or UNKNOWN:
        return rejectWithoutData()

    decision = authorize(
        subject=identity,
        action="document.read",
        resource=document,
        context={ tenant: request.tenant }
    )

    if decision != ALLOW:
        recordDecisionOutcome(decision)  # do not log secrets/tokens
        return rejectWithoutData()

    return retrieveProtectedDocument(document)
```

This pseudocode illustrates a **design rule**, not a substitute for data-access-layer permission checks or race-condition protection. If the subject, permissions, or resource can change between check time and use time (TOCTOU), mechanisms must ensure the check remains valid at execution time: e.g., appropriate transactions/version conditions, query-bound permission checks, or appropriately scoped and time-bounded capability tokens.

Not returning content is the invariant; using `401`, `403`, `404`, or `503` depends on protocol, information-disclosure policy, and error cause. Do not let error messages reveal the existence of projects, accounts, or documents that the caller has no right to know about.

## 5. End-to-end example: safe state of uploaded files

Suppose an application allows users to upload files and scans/inspects their content before sharing them with others. Files are initially untrusted. Writing a file to storage does not mean it is eligible to be downloaded.

### 5.1. State model

```mermaid
stateDiagram-v2
    [*] --> PENDING: User initiates upload request
    PENDING --> QUARANTINED: File ingested successfully
    PENDING --> FAILED: Incomplete / invalid upload
    QUARANTINED --> SCANNING: Authorized worker picks up task
    SCANNING --> APPROVED: Checks pass + valid decision committed
    SCANNING --> REJECTED: Checks fail
    SCANNING --> QUARANTINED: Timeout / retry needed
    SCANNING --> FAILED: Unrecoverable error
    FAILED --> QUARANTINED: Remediated + re-inspection approved
    APPROVED --> REVOKED: Release permission revoked
    APPROVED --> [*]: Cancelled with proper authority
    REJECTED --> [*]: Deleted per policy
    REVOKED --> [*]: Deleted per policy
```

Mandatory condition:

```text
canDownload(file, principal) =
    file.status == APPROVED
    AND verifyCurrentAccess(principal, file) == ALLOW
    AND file.storageLocation is a permitted release location
```

The system must keep the file in an area unreachable via public paths whenever its status is `PENDING`, `QUARANTINED`, `SCANNING`, `FAILED`, `REJECTED`, or `REVOKED`. If scanning fails, leaving it indefinitely in `SCANNING` is also bad: timeouts, retry limits, and stuck-job detection are required, yet **never automatically promote its status to `APPROVED`**.

Note: the diagram depicts an example policy and does not imply every file type needs the same scan step or that every scan result guarantees absolute harmlessness. Real systems must account for file types, intended use, post-upload content processing, and supplemental controls.

### 5.2. Trust boundaries and component privileges

| Component / boundary | Least privilege | Must hold on failure |
|---|---|---|
| Browser → Upload API | Request file creation within permitted account scope | Malformed payload must not create public resources or new permissions |
| Upload API → quarantine store | Write data only into pending area and matching metadata | Partially written files must not appear in release storage |
| Worker → quarantine store | Read file to scan, bounded resource usage | Analysis failures must not release the file or elevate worker privileges |
| Worker → approval status | Only trusted component marks status after verified conditions | `ERROR/UNKNOWN` results cannot transition to `APPROVED` |
| Download API → release store | Read when authorized for exact file and valid status | Timeout during authorization check must not return content |

Defense in depth is achieved by controlling **approval status**, **user download permissions**, **storage access permissions**, and **release paths** together. Even if one check logic point fails, a worker account should still lack permissions to alter all resources or grant public access across the entire store.

### 5.3. Handling non-atomic incomplete operations

A subtle failure: a worker updates `status=APPROVED`, then crashes before moving the file from quarantine to the release location; or moves the file first and fails to update the status. When data and metadata reside in separate stores, do not assume the two operations form a single atomic transaction.

You can design along these lines:

1. **Establish a single authoritative source of state**; download gateways trust only committed release conditions and never infer eligibility from whether the file "exists."
2. **Keep quarantine storage paths directly inaccessible**; copying/moving a file does not inherently grant download permission.
3. **Use an intermediate `READY_TO_PUBLISH` state when needed**, verifying the file is ready before committing `APPROVED` with an appropriate consistency mechanism.
4. **Make operations safely retryable (idempotent)**, using task IDs and conditional state transitions; prevent stale tasks from overwriting newer results.
5. **Reconcile when outcomes are uncertain**, recovering or cleaning up incomplete states. Never interpret "command sent" as "completed."

One way to express the state transition guard:

```text
Approve(fileId, scanResult, expectedVersion):
    require(scanResult == VERIFIED_CLEAN)
    require(file.status == SCANNING)
    require(file.version == expectedVersion)
    require(file.storageReady == true)
    commitStatusTransition(APPROVED, expectedVersion)

If any requirement cannot be confirmed:
    do not publish
    record retry/reconciliation task
```

This snippet is conceptual: `VERIFIED_CLEAN` means "passed applicable inspection policy," not a guarantee of zero malware. Specific database, queue, or object storage primitives must be chosen at implementation time to ensure transitions occur only when conditions hold.

## 6. Decision table when dependencies fail

A solid design specifies behavior before incidents occur. Avoid leaving individual developers to decide ad hoc whether to "ignore the error."

| Observed failure | Must not do | Designed behavior | Recovery and observability |
|---|---|---|---|
| Policy service unresponsive | Treat timeout as `ALLOW` | Reject operations needing authorization decisions; return appropriate error | Bounded timeout/retry, alert, verify dependency availability |
| Token signature or expiration unverifiable | Skip verification | Reject identity; refuse request | Minimal error logging, anomaly tracking, verify key config sync |
| KMS refuses decryption key | Use a default key or store plaintext | Halt operations needing decryption; keep data protected | KMS monitoring, policy-compliant redundancy, recovery runbook |
| File scanner times out | Publish file "to meet deadline" | Keep quarantined; bounded retries or escalate for manual handling | Detect stuck jobs, record state, measure queue depth |
| Permission cache expired or unreadable | Reuse old `allow` indefinitely | Query authoritative permission source; if unreachable, reject sensitive operations | Monitor freshness, support cache invalidation and revocation |
| Critical operation queue full | Silently drop events and report success | Apply backpressure, limit new intake; return pending or error state | Capacity alerts, task tracking, and idempotency |
| Mandatory audit log write fails | Return success without required evidence | Block or use durable persistence per defined policy | Track dropped logs, verify integrity, investigate incident |
| Business flow partially completed | Report "success" based on the first command | Record `PENDING/UNKNOWN` or roll back if feasible; reconcile | Use transaction IDs, detect cross-service errors, ensure safe retries |
| Public recommendation service fails | Shut down all core features | Omit recommendations and serve protected core features | Track errors, recover auxiliary component |

**Distinguish stale data from untrustworthy data:** caching can serve as a fallback only when the system defines explicit scope, versioning, and TTL policies. A revoked `ALLOW` grant does not become valid again merely because the live service is failing. Any fallback mode for sensitive operations must undergo separate security review.

## 7. From isolated errors to cascading failures: timeouts, retries, and circuit breakers

A system can violate security goals even without an explicit "allow on error" branch: when a dependency hangs, workers block indefinitely, resources exhaust, logs fail, and other components overload. Thus, fail secure must also address **fault isolation** and **recovery conditions**.

### 7.1. Timeouts and retries

- **Bounded timeouts:** A call to the policy service must have a reasonable time budget; expiration yields `ERROR`, not `ALLOW`.
- **Selective retries:** Retry only likely transient errors. Bound attempt counts and total duration, applying backoff/jitter so overload is not amplified.
- **Idempotency:** For write operations, retries can cause duplicate effects without idempotency keys, version checks, or unknown-outcome handling.
- **Preserve security constraints:** Never fall back to a less-protected endpoint or skip conditional checks after several failed retries.

Example: a permission-grant command is sent and the connection drops, leaving the client unsure whether the grant took effect. Retrying without idempotency or current-state lookup can grant duplicate or unintended permissions. Design should assign operation IDs, store outcomes consistently, and allow querying state before retrying.

### 7.2. Circuit breakers and controlled degradation

A **circuit breaker** temporarily stops calling a failing dependency to curb cascading failures. Yet **an open circuit** must never be interpreted as "skip controls":

```text
if authorizationCircuit == OPEN:
    return ERROR_WITHOUT_PROTECTED_DATA

if scanCircuit == OPEN:
    acceptNewUploadsOnlyIfCanQuarantineSafely()
    neverMarkUnscannedFilesAsPublished()
```

The application may continue serving features independent of the failing control, such as public help pages; reading private data must remain protected as usual.

### 7.3. Isolating failures through privileges and resources

Least privilege and attack surface reduction reinforce fail secure: a file-analysis worker needs no permission to modify authorization configs; a read-only API needs no permission to delete data; separate resource pools and queues prevent one bad workload from exhausting the entire service. Limiting CPU, memory, connections, concurrency, and input sizes turns overload into controlled rejection rather than undefined behavior.

## 8. Common design pitfalls

### 8.1. "Ignore on exception"

```text
try:
    checkAuthorization()
catch:
    log("policy unavailable")
    continueBusinessOperation()   # WRONG: turns protection failure into grant
```

The right approach ensures it is **impossible to enter the protected operation** without a valid allow decision. Logging an error while proceeding anyway is not fail secure.

### 8.2. Overly broad default configurations

If a policy file fails to load and the service falls back to `allow_all`, a deployment mistake accidentally opens broad access. Design must specify mandatory configs, behavior when configs are empty/invalid, and drift detection. When special recovery modes are needed, exception privileges must be bounded, strictly authenticated, audited, and formally approved.

### 8.3. Reporting success before committing state

An API returning `200 OK` right after pushing a message to a queue does not mean background work succeeded. For async processing, responses must accurately convey "accepted" versus "completed"; clients need a way to check status. If the queue did not durably accept the task, never report reliable acceptance.

### 8.4. Unprotected fallback paths

When a primary service fails, legacy endpoints, data replicas, temporary URLs, admin pages, or direct download paths may be turned on to rescue operations. If those paths skip authentication, authorization limits, or data protection, they become bypasses around primary controls. Document **every path capable of reaching an asset**, including backup, recovery, and internal task paths.

### 8.5. Error logs leaking data

Fail secure is not only about refusing properly. On failure, responses and logs must not inadvertently record full tokens, passwords, API keys, connection strings, profile data, or sensitive stack traces to unprotected destinations. Logs should supply correlation IDs, error categories, and minimal diagnostic context; log access must also be restricted.

## 9. Six-step review process for a fail secure decision before deployment

For each critical feature, structure reviews across six steps:

1. **Identify assets and trust boundaries.** Who submits commands/data, who may alter state, and which component holds authoritative state?
2. **Write security invariants.** For example, "never return profile data without a valid `ALLOW` decision for the subject, action, and object."
3. **Enumerate states and failures.** Distinguish success, denial, pending, indeterminate, recoverable errors, and errors requiring intervention.
4. **Design state transition paths.** Ensure no failure step transitions from unapproved to public or confirmed; restrict who may change state.
5. **Design recovery and observability.** Timeouts, retries, resource limits, idempotency, reconciliation, alerts, and manual procedures must have clear conditions.
6. **Define required test evidence.** Specify dependency outage, timeout, disconnect, invalid data, race condition, and permission revocation tests for implementation/QA verification.

### Condensed Architecture Decision Record (ADR) template

| Item | Illustrative content |
|---|---|
| **Context** | Download API depends on the authorization service, which can time out under heavy load. |
| **Asset** | Private documents belonging to each project group. |
| **Invariant** | Allow downloads only when a valid `ALLOW` holds for the exact user, action, and document. |
| **Option A** | On policy service failure, use the last cached permission indefinitely. |
| **Option B** | Reject downloads when permission is indeterminate; bound timeouts and build redundancy for the policy service. |
| **Decision** | Choose B. |
| **Rationale** | A may keep honoring revoked or wrong-context permissions; B preserves the security invariant. |
| **Trade-off** | Authorized users may temporarily be unable to download during dependency outages; requires monitoring, SLAs, and recovery procedures. |
| **Evidence** | Test timeouts, malformed policy responses, disconnects, permission revocation, retries, cross-tenant access, and caching behavior. |
| **Residual risk** | Prolonged outages reduce availability; requires blast-radius containment and incident response procedures. |

An ADR prevents future performance optimizations from unintentionally flipping "unknown permission → deny" into "unknown permission → allow." It also feeds directly into testing and post-deployment monitoring.

## 10. Practice: choosing the safe state

**Scenario 1 – Authorization:** A user is viewing a private document. The policy service times out, though the user previously held permission. The team proposes serving from cache indefinitely "not to disrupt the service."

**Question:** What is the invariant? Should it deny or allow? Which conditions could make a cache design acceptable?

**Hint:** A valid `ALLOW` in the current context is required. Indefinite past permissions cannot serve as proof; if caching exists, key scope by user/resource/action/context, TTL, revocation, and per-operation risk level must all be defined. When those guarantees cannot be upheld, do not return content.

**Scenario 2 – File scanning:** A file-scanning worker crashes after the file is saved to storage, yet before release. Product needs to show the user a status.

**Question:** Where is the file kept? Which state fits? Can it auto-retry? When may it be released?

**Hint:** Keep in quarantine; record `QUARANTINED`, `PENDING_RETRY`, or an equivalent error state. Retry with bounds and idempotency. Release only after inspection meets policy and the state transition commits; the user receives a pending/error status rather than a public download URL.

**Scenario 3 – Payment:** A payment service sends a charge command to a third party and loses connectivity, unsure whether the transaction was recorded. The API plans to resend immediately and report "paid."

**Question:** Why is this a security/integrity issue? What state should be designed?

**Hint:** Lack of response cannot be equated with failure or success. Transaction/idempotency keys, `PENDING/UNKNOWN` state, and reconciliation queries are required, finalizing state only with sufficient proof. Prevent duplicate actions and prevent entitlements from being granted based on an unconfirmed command.

**Scenario 4 – Human-safety-impacting systems:** Fire exit doors in a building must select a power-loss state.

**Question:** Can the "always lock on power loss" rule be applied?

**Hint:** No. Evacuation safety and legal regulations may require unlocking during power outages. You must evaluate the hazard model, physical safety requirements, access controls, and applicable regulations; choices cannot be derived solely from data-access denial rules.

## 11. Design and verification handoff checklist

- [ ] Identified **assets, subjects, operations, and trust boundaries**?
- [ ] Documented security invariants and permitted states when the system fails?
- [ ] Confirmed `UNKNOWN`, `ERROR`, timeouts, and invalid responses cannot be mistaken for `ALLOW`?
- [ ] Intermediate states, pending files/transactions, and partially completed operations have clear recovery paths?
- [ ] Retries, timeouts, circuit breakers, queue limits, and idempotency have been considered?
- [ ] Secondary control layers and least privilege prevent a single failure from widening the blast radius?
- [ ] Fallback paths, caches, direct URLs, admin tools, and recovery flows uphold matching policies?
- [ ] Error messages and logs avoid exposing sensitive data while providing sufficient incident-handling detail?
- [ ] Defined behavior when mandatory logging, KMS, policy service, queues, or data stores are unavailable?
- [ ] Defined test criteria for partial failures, malformed data, revoked permissions, race conditions, and overload?
- [ ] Assigned an accountable owner to accept trade-offs among security, availability, performance, and human safety?

**Key takeaway:** Failing safely is a **verifiable design decision**. Define which states still protect assets, map all failure state transitions, reject operations lacking sufficient authorization proof, bound the impact of failing dependencies, and design controlled recovery paths. That way, secure defaults, least privilege, and defense in depth remain effective even when the system does not operate as expected.
