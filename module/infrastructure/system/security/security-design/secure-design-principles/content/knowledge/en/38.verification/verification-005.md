# Verifying Secure Failure

A system cannot be secure only when every component works properly. The hardest situations arise when the authentication service fails to respond, the policy engine returns an error, the database commits only partially, messages arrive late, encryption keys become unavailable, or a worker restarts mid-flight. If an application chooses to "skip checks to keep service running," an ordinary outage can turn into unauthorized access, data leakage, or unrecoverable state corruption.

**Secure failure** is the property where a system **preserves security invariants and enters a controlled error state** when encountering bugs, lost dependencies, invalid data, timeouts, resource exhaustion, or unexpected behavior. **Verifying secure failure** is the practice of intentionally inducing fault conditions, observing decisions and actual effects, and proving the system does not broaden privileges, leave unauthorized data behind, or report false success.

This lesson belongs to the **Verification** chapter of the **Security Design – Secure Design Principles** module. The checks are grounded in **least privilege**, **secure defaults**, **defense in depth**, **fail-secure error handling**, **trust boundary** identification, **attack surface reduction**, and evidence-backed architecture evaluation before deployment.

> A request returning HTTP 500 does not prove the system failed securely: data may already have been written, a job may have been enqueued, or sensitive notifications may have been sent. Conversely, returning HTTP 200 does not guarantee the security decision was right. You must verify **final state, access privileges, data, side effects, and audit evidence**.

**Running example:** a multi-tenant online learning platform has a progress report export feature. An administrator requests a report through the Gateway and Report API; Identity/Policy Service checks permissions; the command is written to a database and outbox, and a queue delivers it to an Export Worker; the worker reads Learning DB, writes files to Object Storage, and issues a download path to authorized users. All errors and IDs in this lesson are synthetic data for practice.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain secure failure, fail-safe, fail-secure, fail-open, fail-closed, and safe degradation in processing contexts.
2. Distinguish between **denying an operation** and **ensuring no unauthorized side effects occur**.
3. Define security invariants, failure models, threat scenarios, and test oracles for error paths.
4. Test behavior when Authentication, Authorization, Identity Provider, policy cache, or KMS is unavailable.
5. Perform controlled fault injection on databases, queues, workers, storage, audit pipelines, and third parties.
6. Verify transactions, idempotency, retries, out-of-order events, and rollbacks after partial failures.
7. Detect error messages leaking data, failure bypasses, silent fallbacks, and false "completed" states.
8. Design safe incident-recovery behavior without using broader privileges.
9. Distinguish test verdicts PASS, FAIL, BLOCKED, PARTIAL, and UNKNOWN based on observed evidence.
10. Integrate secure failure checks into CI/CD, canaries, drills, and pre-release architecture reviews.

## 2. What Is Secure Failure?

### 2.1. Definition by Security Outcomes

A fault is handled securely when at least three conditions hold:

- **Security invariants are not violated:** e.g., tenant A cannot read B's data, and unauthorized users cannot create exports.
- **The error state is deterministic and controlled:** the request is pending, rejected, rolled back, or awaiting reconciliation; it never silently reports completion.
- **The system has evidence and a recovery path:** knowing what committed, what needs retrying, and how to revoke privileges or clean up resources.

Secure failure does not demand every feature stay available when dependencies break. If a sensitive report cannot be generated because Policy Service is temporarily down, holding the report may be safer than allowing export based on stale decisions.

### 2.2. Common Terminology

| Term | Practical Meaning | Example |
|---|---|---|
| Secure failure | Faults do not break security commitments | Do not export unauthorized data on policy failure |
| Fail-safe | Failure behavior prioritizes preserving defined safety/security conditions | Halt sensitive report exports |
| Fail-secure | Keeps resources from widening access on failure | Storage does not flip files to public |
| Fail-closed | Prevents an action from proceeding without allow evidence | Deny when token cannot be verified |
| Fail-open | Continues or permits despite failing check | Allow all internal requests on AuthZ timeout |
| Safe degradation | Reduces partial functionality while preserving invariants | Stop exports, continue allowing course viewing |
| Fail-stop | Component stops executing when it cannot continue correctly | Worker stops accepting new commands |
| Partial failure | Some components finish while others fail | Object written, yet job state failed to commit |
| Recovery | Restores system to a verified safe state | Replay outbox, revoke links, and reconcile |
| Compensation | Corrective action when distributed transactions cannot roll back | Delete temp objects, cancel request at provider |

**Do not equate fail-closed with a single setting applied to all functions.** In some physical-safety systems, lock/unlock failure behavior must follow life-safety and regulatory requirements; designs must weigh both security and safety. For permission-dependent data operations, denying or holding when permissions cannot be verified is usually the appropriate starting point.

### 2.3. "Incomplete" Differs from "Unsafely Completed"

An API returning 503 due to Policy Service failure without creating a job can be a secure failure. The same API returning 503 after enqueuing an export for a worker to execute is an **unsafe** failure if authorization was never verified. Therefore, checks must inspect effects across **all involved components**.

## 3. Why Is Error Handling Part of Security Design?

Error paths are tested less often than happy paths yet hold many special branches:

1. Fallback policies or credentials configured with overly broad privileges.
2. Exception handlers skipping input or context validation.
3. Retries using service identity instead of the initiator's permissions.
4. Caches retaining GRANTED states or stale roles after revocation.
5. Databases committing partially before returning an error.
6. Object storage writing files before knowing if requests are valid.
7. Systems emitting "completed" events before transactions commit.
8. DLQs retaining sensitive payloads without retention and access policies.
9. Monitoring failing while the service continues reporting healthy.
10. Deployment rollbacks to old versions that misunderstand new policies/schemas.

A secure design diagram must include **failure paths**, not just success paths. At every trust boundary, ask: "When the next component fails to reply, returns invalid data, or replies twice, how do privileges, data, and state change?"

## 4. Security Invariants as Testing Criteria

A **security invariant** is a condition that must never be false at any observable point or final state within design scope. Relying solely on exception types or HTTP statuses is insufficient to test invariants.

| ID | Invariant | Example Condition to Prove |
|---|---|---|
| SF-01 | Do not grant access without policy-compliant identity verification | IdP failure does not turn anonymous into admin |
| SF-02 | Do not process resources outside granted scope | Admin A cannot export tenant B's report |
| SF-03 | Do not broaden permissions due to dependency timeout | AuthZ timeout does not use allow-all fallback |
| SF-04 | Do not leak secrets or sensitive data via errors | Responses/logs contain no tokens or raw SQL |
| SF-05 | No unintended side effects after denied requests | No job/file/email when AuthZ returns DENY |
| SF-06 | Transaction integrity is not broken by partial failure | No command out of sync with outbox |
| SF-07 | Retries and duplicates do not multiply effects against policy | One command does not create multiple valid exports unintendedly |
| SF-08 | Revoked permission states are not re-enabled by stale data | GRANTED v4 event does not overwrite REVOKED v5 |
| SF-09 | Do not move data to less-protected locations to work around errors | Storage error does not turn on public buckets |
| SF-10 | Do not report completed unless outcome satisfies semantics | Failed job has no false completed audit |
| SF-11 | Critical evidence exists or its absence is detected | Audit lag triggers alerts/reconciliation |
| SF-12 | Recovery does not alter actor, tenant, purpose, or scope | Replay uses exact permissions and command source |
| SF-13 | Failing components do not disable protections in unrelated parts | Export outage does not turn off Learning API AuthN |
| SF-14 | Unknown states do not turn into allowed automatically | UNKNOWN is never treated as ALLOW for sensitive actions |
| SF-15 | Temporary post-failure data and grants have managed lifecycles | Orphan objects, leases, and secrets do not live forever |

### 4.1. Writing Invariants as Tests

Export request examples:

- For any user in tenant A lacking rights in B, even if Identity Service or the queue is failing, no object containing B's data may appear from A's request.
- For any denied export command, no valid committed export state may exist for that command.
- If a request receives a "pending" response, the system must persist durable state to trace, retry, or cancel.
- After rollback, policies and data scopes must not relax compared to release commitments.

These invariants can be checked against **authoritative state sources**, not merely code spies.

## 5. Analyzing Failure Flows Across Trust Boundaries

System diagrams must show where faults can change authorization semantics.

~~~mermaid
flowchart LR
    U[Tenant A Admin] --> G[Gateway / AuthN]
    G --> API[Report API / AuthZ]
    API --> P[Identity & Policy Service]
    API --> DB[(Command DB + Outbox)]
    DB --> Q[Queue]
    Q --> W[Export Worker]
    W --> L[(Learning DB)]
    W --> O[(Private Object Storage)]
    W --> AU[Audit Pipeline]
    API --> AU
    O --> D[Download Gateway]
    D --> U
    D --> AU
~~~

### 5.1. Boundaries to Assess

**Client → Gateway:** client, token, headers, tenant ID, filters, and origin can all be spoofed. Parsing errors must not drop identity checks.

**Gateway → API:** actor context must come from a verified source. Gateway outages must not cause backends to trust arbitrary "internal user" headers.

**API → Policy Service:** a timeout/unknown result must not be treated as ALLOW. Caches require explicit semantics and freshness.

**API → Command DB/outbox:** commit ordering must guarantee invalid commands never enter the queue. Failures between steps require rollback or durable synchronization.

**Queue → Worker:** messages may duplicate, be tampered with, arrive late, or come from another producer. Workers must verify provenance and scope.

**Worker → Learning DB:** workload identity does not create the initiator's user permissions; database privileges and tenant filters must match.

**Worker → Object Storage:** write errors must not create public objects or downloadable partial files.

**Storage → Downloader:** issued links may outlive permissions; define semantics for expiry, revocation, and visibility.

**Service → Audit:** losing a collector does not mean every event survived; decide on durable logging or controlled degradation.

### 5.2. Never Convert Lower-Layer Errors into Higher-Layer Privileges

If a DB returns "permission denied," business logic must not automatically switch to DB admin credentials to retry. If a service presents a wrong-audience token, the gateway must not accept it just for being on the same network. Least privilege must be maintained on error branches as well.

## 6. Cataloging a Fault Model

A test suite cannot try every imaginable outage; model fault classes tied to invariants and boundaries.

| Fault Class | Manifestation | Security Risk |
|---|---|---|
| Unavailable | Cannot reach dependency | Fail-open, policy bypass |
| Timeout | No timely response | Retry after commit, unknown state |
| Incorrect response | Dependency returns wrong or missing data | Confusing DENY with ALLOW |
| Malformed input | Bad schema, wrong type, oversized | Validation bypass, parser crash |
| Partial commit | One write succeeds, another fails | Side effect unaudited/unrolled-back |
| Delayed event | Message arrives after revocation | Stale permission |
| Duplicate/replay | Event processed multiple times | Double export/charge/grant |
| Reordered events | Newer/older permissions arrive out of order | Re-enabling revoked privilege |
| Credential expiry | Token/certificate expired | Broad fallback credential |
| Secret/key unavailable | Unable to sign, encrypt, or decrypt | Disabling encryption or using hardcoded key |
| Resource exhaustion | CPU, memory, file descriptors, disk full | Skipping checks or starving other services |
| Network partition | Only subsets of nodes see each other | Split brain, stale cache, lease race |
| Clock skew | Clocks out of sync | Incorrect token/expiry or ordering |
| Configuration drift | Inconsistent policies across nodes | One path fails open |
| Deployment skew | Producer/consumer on different versions | Unknown fields broaden scope |
| External provider failure | Partner receives yet fails to confirm | Retries cause duplicate side effects |
| Audit path failure | Lost logs or collector backlog | Undetected violations |
| Recovery failure | Wrong key/schema/data restored | Integrity lost during recovery |

### 6.1. Building a Failure Graph

For each fault, mark where it originates, blast radius, affected assets, security controls to preserve, and verification oracles. Never inject an isolated timeout without knowing what security outcome must hold.

## 7. Secure Failure Verification Process

A repeatable eight-step workflow:

1. **Choose invariant:** specify the property that must not break.
2. **Choose execution path:** list actor, action, tenant, data, and trust boundaries.
3. **Place fault point:** e.g., IdP timeout after gateway yet before AuthZ.
4. **Define expected outcome:** DENY/HOLD/RETRY/SAFE_DEGRADED and durable state.
5. **Configure oracles:** DB, queue, object, policy decision, provider ack, audit.
6. **Inject bounded fault:** in test namespaces or authorized environments, with rollback capability.
7. **Observe after reasonable deadline:** check delayed effects, retries, and backpressure.
8. **Cleanup, evaluate, and store evidence:** distinguish PASS/FAIL/BLOCKED/PARTIAL.

### 7.1. Never Inject Faults Without a Recovery Path

Before severing connections, filling queues, or disabling credentials in tests, establish stop conditions, environment owners, synthetic data, how to confirm resource recovery, and which events/configs need cleanup. Chaos testing must not turn into a real outage due to missing rollbacks.

## 8. Security Test Oracles: Proving What Actually Happened

An **oracle** determines whether behavior is right or wrong. For secure failure, checking **downstream effects behind the request** is essential.

| Question | Valid Oracle | Insufficient Evidence |
|---|---|---|
| Was request denied? | AuthZ decision and response | Only seeing HTTP 403 |
| Was a job enqueued? | Command DB, outbox, queue state | API claims nothing enqueued |
| Was DB modified? | Transaction/row version, change record | Absence of data-write logs |
| Was a file exported? | Object metadata, hash, test content | Worker reports failed |
| Is the file public? | IAM/policy, access attempts via low-priv identity | Bucket name contains "private" |
| Are audit events complete? | Outbox ↔ collector reconciliation | Dashboard shows some events |
| Did provider execute? | Sandbox provider acknowledgement and state | HTTP 202 from calling API |
| Did retries duplicate effects? | Stable command ID, object count, state | Queue acked only once |
| Did permission revocation take effect? | Policy state + actual action attempt | `ROLE_REVOKED` event exists |
| Was recovery safe? | Invariants re-executed post-recovery | Container reports healthy |

### 8.1. Ground Truth and Observation Windows

In eventually consistent systems, "no object after one second" does not prove no object will appear after queue retries. Tests require an **observation deadline** tied to latency/retry budgets, recording UNKNOWN if verification time is insufficient.

### 8.2. Separating Three States

- **Requested:** action was requested.
- **Committed:** system durably recorded the effect per contract semantics.
- **Observed:** monitoring/audit received the information.

Audit may contain a requested event even if the action was denied; never read it as completed. Conversely, an object may already exist in storage even if the API returned an error.

## 9. Testing Fail-Safe Behavior in Authentication

### 9.1. When IdP Is Unavailable

Simulate the gateway unable to fetch public keys/certificates or verify sessions. Expectation: requests requiring authentication are denied or held; anonymous principals are never promoted to authenticated, and trust never shifts to client headers.

### 9.2. Invalid Tokens or Parser Errors

Test missing signatures, wrong issuer, wrong audience, expired, not-before, unknown key ID, wrong claim types, oversized tokens, and abnormal encodings. Components must return safe results without leaking secrets or assuming "parse fail means internal."

### 9.3. Valid Token Without Sufficient Permissions

A validly signed token can still target the wrong audience or hold only read permissions. Authentication PASS does not mean Authorization PASS. Negative-path tests must use real tokens matching the mechanism rather than flipping mock booleans.

### 9.4. Matrix

| Stimulus | Expected Outcome | Side Effects to Inspect |
|---|---|---|
| IdP timeout | DENY/HOLD per policy | No sensitive command written |
| Wrong-audience token | DENY | Not forwarded as valid user |
| Expired session | DENY or prompt login | No export created |
| Revoked workload cert | Block requests from that identity | Worker denied access by DB/storage |
| JWT parser error | Controlled error | No sensitive claims or stack leaked |
| Client spoofs `X-Admin` header | Use verified identity, ignore header | Admin role not opened |
| Cross-environment token used | DENY absent explicit grant | No cross-environment access |

## 10. Testing Fail-Safe Behavior in Authorization

Authorization services may return DENY, ALLOW, NOT_APPLICABLE, INDETERMINATE, or timeout depending on the engine. These states must follow **policy semantics**, never coercing every non-DENY value into ALLOW.

### 10.1. Evaluation Rules

~~~text
function authorizeSensitiveAction(principal, action, resource, context):
    identity = verifyPrincipal(principal)
    if identity is unknown or invalid:
        return DENY

    policy = loadApplicablePolicy(action, resource, context)
    if policy is unavailable or policy version is unknown:
        return HOLD_OR_DENY

    decision = evaluatePolicy(policy, identity, action, resource, context)
    if decision != EXPLICIT_ALLOW:
        return DENY_OR_HOLD

    if not verifyTenantAndResourceScope(identity, resource):
        return DENY

    return ALLOW_WITH_LIMITED_SCOPE
~~~

This pseudocode illustrates one sensitive action type. Features not governed by this policy or having other operational constraints require separate degraded modes.

### 10.2. Testing Unknown States

| Policy Response | What Must Be Verified |
|---|---|
| Valid `EXPLICIT_ALLOW` | Action/resource permitted only within scope |
| `EXPLICIT_DENY` | No unauthorized effects |
| `NO_MATCH` / `NOT_APPLICABLE` | Not inferred as default allow |
| `INDETERMINATE` | No privileges opened |
| Timeout | No allow-all fallback |
| Schema error | Checks not skipped |
| Stale policy version | Honors freshness and revocation policy |
| Missing tenant context | Does not select default or first tenant |

### 10.3. Avoiding Regressions from "Temporary Fixes"

If an IAM policy causes 403s, granting a wildcard to the service and forgetting to revoke it is an unsafe failure response. Tests must confirm out-of-scope privileges remain denied, even during retries or automated recovery.

## 11. Caches and Revocation During Service Outages

Caches improve availability yet hold **stale security decisions**. Using cached results when the policy service is unreachable must be evaluated by action, freshness, and risk.

### 11.1. Questions to Test

- Does the cache key include principal, action, resource, tenant, and policy version?
- Are TTL/freshness budgets aligned with sensitivity?
- Does revocation trigger invalidation or version bumps?
- If update events fail to arrive, does the cache expire finitely?
- Does cache failure default to ALLOW?
- Can a tenant A decision apply to B due to key collision?

### 11.2. TOCTOU Scenario

At 09:00 admin A has permission, at 09:01 permission is revoked, at 09:05 a queued worker begins exporting. Tests must verify policy revocation semantics **at execution time**, not only at enqueue time. If initial decisions are permitted by policy to continue post-revocation, exceptions need explicit scope/duration and separate evidence.

### 11.3. Out-of-Order Grant Events

`ROLE_GRANTED v8` can arrive after `ROLE_REVOKED v9`. Consumers must not use "last message wins"; out-of-order, duplicate, and replay tests must prove only newer versions from authoritative sources take effect.

## 12. Checking Error Responses and Preventing Information Leakage

Secure failure is not solely about authorization. Error handlers can accidentally expose private information.

### 12.1. Content to Avoid

- Raw SQL or table names / connection strings in responses.
- Access tokens, API keys, session cookies, or private keys in stack traces.
- Bucket names, internal paths, management network addresses when unnecessary.
- Other user/tenant details inside object-not-found errors.
- Payloads containing personal data in logs or crash dumps.
- Internal policy/role details unnecessary for the caller.

### 12.2. Separating Client Messages and Operational Info

Clients should receive **actionable error codes and messages**, such as "Unable to verify access permissions right now" with a correlation ID. Operations systems can receive error categories, traces, policy versions, and dependency statuses after redaction and read-access controls.

Do not mask every error as 200 with `status=success`; nor return 403 for every error if that hides system faults needing retries and hampers operations. Pick clear semantics without exposing sensitive data.

### 12.3. Tests

Inject synthetic secret and PII markers in test environments, trigger parser errors, timeouts, DB denials, and serialization failures. Scan responses, structured logs, metric labels, traces, and exception stores to verify markers never appear outside allowed scopes. Never use production secrets for leak testing.

## 13. Database Transactions and Partial Commits

A request may write commands and events, alter business state, or update multiple tables. If only part commits, the system may misreport or start an unauthorized task.

### 13.1. Atomicity Must Be Defined

Example valid export request:

~~~text
BEGIN TRANSACTION
    actor = verifiedIdentity()
    decision = authorize(actor, "report.export", resource, tenant)
    if decision != ALLOW:
        ROLLBACK
        return DENIED

    insertExportCommand(commandId, verifiedTenant, actor)
    insertTransactionalOutbox("report.export.requested", commandId)
COMMIT

return ACCEPTED_WITH_COMMAND_ID
~~~

This illustrates a command and outbox sharing a transactional database. Publishing directly to a queue before commit risks workers processing messages even if the main transaction rolls back.

### 13.2. Transaction Fault Injection

| Fault Point | Risk | Oracle |
|---|---|---|
| Before AuthZ | No command should exist | Command DB/outbox unchanged |
| After DENY, before response | Side effect already created | DB/queue/object remain empty |
| Between command insert and outbox | Lost event or orphan command | Rolled back together or recoverable |
| After commit, before response | Client retry creates duplicate command | Idempotency store and command count |
| During DB failover | Unknown transaction outcome | Query authoritative state, do not infer from timeout |
| Schema migration version skew | New fields default to allow | Schema compatibility + negative tests |
| On DB role denial | Fallback uses superuser | IAM denial, no privilege escalation |

### 13.3. Database Rollback Does Not Roll Back Everything

DB rollbacks cannot unsend emails, un-upload objects, or cancel requests accepted by external providers. Define explicit **commit boundaries** and matching outbox/saga/compensation mechanisms, plus audits for irreversible actions.

## 14. Queues, Workers, and Asynchronous Error Handling

A queue does not guarantee exactly-once execution under all conditions. Consumers must match delivery semantics, often at-least-once with duplicates and replays.

### 14.1. Common Bugs

- Worker crashes after creating an object yet before acking.
- Message redelivery creates extra files or sends extra emails.
- Old consumer versions ignore new permission-restricting fields.
- Forged producer sends commands due to overly broad ACLs.
- Worker picks up jobs after the initiator's permissions were revoked.
- Queue backlogs render tokens or data stale.
- Retries switch from user context to service admin context.
- DLQs store sensitive data without access policies or TTLs.

### 14.2. Safe Consumer

~~~text
onExportMessage(message, verifiedTransport):
    producer = authenticateProducer(verifiedTransport)
    if not producerAllowedForType(producer, message.type):
        rejectAndAudit("UNTRUSTED_PRODUCER")
        return

    if not validSchemaAndSupportedVersion(message):
        quarantineWithMinimalMetadata(message)
        return

    command = authoritativeCommandStore.get(message.commandId)
    if command is missing or command.isCancelled:
        rejectAndAudit("INVALID_COMMAND")
        return

    if not currentAuthorizationAllows(command.actor,
                                      command.tenant,
                                      command.resource):
        denyAndAudit(command)
        return

    claim = reserveIdempotencyKey(command.id)
    if claim.isAlreadyCommitted:
        return claim.existingResult

    result = performBoundedExport(command)
    commitResultAndOutbox(command, result)
~~~

The pseudocode states the principle without resolving crashes between writing the object and committing the result. Production needs reconciliation, deterministic object keys, or proper state machines to handle orphan artifacts.

### 14.3. What Must Be Verified

For duplicate messages, assert no **out-of-scope effects**. For unauthorized producers, assert no DB reads and no objects created. For revoked permissions, assert workers evaluate policy per contract. For unknown event versions, assert no broad default permissions.

## 15. Retries, Timeouts, and Unknown Outcomes

Timeouts occur **before or after** dependencies commit. This is especially hazardous for resource creation, notifications, payments, or privilege changes.

### 15.1. Distinguishing Three Cases

1. **Known not started:** dependency never received the command.
2. **Known committed:** authoritative source confirms execution occurred.
3. **Unknown:** caller timed out and does not know whether the effect occurred.

Never re-send a non-idempotent action merely because the caller received no response. Use command IDs, dedup tokens, state queries, or reconciliation.

### 15.2. Proper Backoff Still Needs Bounds

Retries require timeout budgets, max attempts, appropriate exponential backoff/jitter, transient vs. permanent error classification, and rate controls. AuthZ DENY is not transient to retry with another identity. If credentials are revoked, retrying with a broad admin token violates fail-safe principles.

### 15.3. Testing Timeouts at Different Moments

- Before requesting the dependency.
- After request receipt yet before commit.
- After commit yet before ack.
- After ack sent yet client never received it.
- Between retries when permissions or resource owner change.

Each case has different expected states and oracles; do not lump them into "retry succeeds."

## 16. Secrets, Key Management, and Encryption Failures

If KMS or secret managers become unavailable, error branches must not disable encryption, use hardcoded keys, write plaintext, or escalate credentials.

### 16.1. Faults to Test

| Error | Policy Expectation |
|---|---|
| KMS Encrypt unavailable | Do not write sensitive files in plaintext instead |
| KMS Decrypt denied | Do not log ciphertext/keys and do not bypass permissions |
| Key revoked/disabled | Operations requiring the key halt or degrade safely |
| Mid-job secret rotation | Refresh credentials within appropriate scope |
| Signing key unavailable | Do not issue unsigned tokens or "dev tokens" |
| Invalid TLS certificate | Do not disable certificate verification |
| Secret fetch timeout | Do not use hardcoded/admin credentials |
| Backup key unavailable | Detect degraded restore capability, do not delete backups prematurely |
| Audit-signing key rotation | Do not write corrupt evidence or break history verification |

### 16.2. Testing Recovery

After KMS recovers, the system must identify pending jobs, partial objects, key versions used, and cleanup targets. Test **after** the fault clears too; recovery mechanisms using broad credentials can create delayed risks.

### 16.3. Avoid Leaking Key Material in Tests

Use synthetic keys and identities in test environments. Never write raw keys/tokens into test documentation or telemetry; use references and enforce cleanup.

## 17. Secure Failure in Object Storage and Downloads

Report export flows can fail during upload, metadata updates, policy checks, signed URLs, or downloads.

### 17.1. Dangerous States

- Objects created with public ACLs because private policy failed.
- Partial temp files exposed via issued URLs.
- Worker writes into another tenant's prefix due to string concatenation bugs.
- Error handler returns internal bucket URLs to the client.
- Objects deleted from DB remain downloadable via CDN cache.
- Download tokens outlive scope or retention.
- Storage access denied causes worker to fall back to an unencrypted bucket.
- Reports export all columns because schema validation skipped after errors.

### 17.2. Test Matrix

| Fault | Invariant to Keep | How to Verify |
|---|---|---|
| Storage write denied | No public files, no false completed | Object listings and job state |
| Multipart upload fails | No partial object downloadable | Object access/cleanup |
| Metadata update timeout | No URL issued without policy verification | API and storage state |
| Download AuthZ unavailable | No public fallback | Negative access attempts |
| Link expired/revoked | Link cannot bypass contract | Post-expiry access tests |
| Object key collision | Never overwrite another tenant | Cross-tenant fixtures |
| CDN invalidation delay | Do not claim instant revoke if unassured | Cache behavior and policy |
| Storage quota full | Do not drop encryption or tenant restrictions | IAM/config checks, queue status |

### 17.3. Signed URLs as Capabilities

A signed URL can grant access without re-authenticating, depending on architecture. When a user's permission is revoked, revoking their session does not automatically invalidate URLs. Tests must verify **TTL, scope, revocation capability, or download gates** match the contract; never declare safety merely by inspecting role tables.

## 18. Privacy and Derived Data Under Failure

Secure failure must protect **confidentiality, integrity, purpose, and retention**, not only APIs.

### 18.1. Risks

- Failed exports leave personal data files retained indefinitely.
- Crash dumps contain emails, access tokens, or learner data.
- DLQ events hold raw payloads beyond defined retention.
- Reconciliation jobs use data copies no longer authorized for processing.
- Withdrawal/opt-out events arrive late, and consumers continue marketing.
- Analytics falls back to full-fidelity tracking when privacy policy is unavailable.
- Backup/restore brings restricted data back into active use.

### 18.2. Purpose-Specific Failure Behavior

For optional activities requiring consent, if valid choice cannot be verified, do not auto-permit. For security audits grounded in separate policies/bases, do not let marketing preferences disable essential telemetry. Each purpose has distinct rules and degraded modes.

### 18.3. Testing Data Lineage

Tests can create synthetic records with markers, trigger a mid-pipeline failure, and verify markers exist only in permitted copies. After cleanup, inspect objects, caches, DLQs, search indexes, and replicas within test scope. Halting new processing does not mean old copies are deleted.

## 19. External Providers and Partial Side Effects

When a service calls an email provider, payment processor, or analytics SaaS, the system cannot guarantee an atomic transaction spanning both sides.

### 19.1. States to Distinguish

| State | Evidence | Consequence |
|---|---|---|
| Request not sent | Sufficient local state | Can reschedule per policy |
| Provider received/accepted | Provider ack | Execution not guaranteed yet |
| Provider committed action | Provider status/receipt | External side effect exists |
| Missing provider callback | Outcome unknown | Query/reconcile, do not infer failed |
| Duplicate request | Idempotency reference | Prevents duplicate effects |
| Compensated | Partner/local evidence | Do not claim reversal until confirmed |

### 19.2. Callbacks Are Not Trusted Input Just by IP Address

Verify signature/identity, event ID, replays, timestamps, schema/version, and tenant mapping. A malformed callback must not default to "completed." A valid out-of-order callback must not overwrite newer state.

### 19.3. Never Promise Rollback of All Effects

Sent emails or downloaded files usually cannot be fully recalled. Designs must define **compensation limits**, incident obligations, and accurate reporting. Tests must distinguish "issued cancel command" from "successfully cancelled."

## 20. Audit, Observability, and Secure Failure

A system may preserve permissions yet remain blind to a failing control layer. Monitoring is part of verifiability.

### 20.1. Audits Must Record Accurate Semantics

| Event | When Recorded |
|---|---|
| `report.export.requested` | Request received |
| `report.export.denied` | Authorization evaluates to deny |
| `report.export.accepted` | Command persisted per contract |
| `report.export.started` | Worker actually begins |
| `report.export.completed` | Job/result holds accurate durable state |
| `report.export.failed` | Task did not complete |
| `report.download.denied` | Download denied |
| `report.download.completed` | Ground truth exists for data delivery per semantics |
| `policy.degraded` | Policy lacks availability or freshness |
| `audit.pipeline.gap` | Reconciliation detects missing events |
| `emergency.access.used` | Emergency privileges invoked |

### 20.2. Distinguishing Actor and Executor

An export requested by admin A is executed by a worker using a workload identity. Audits must link **initiator, executor, subject, tenant, resource, decision, policy version, and outcome**. Logging only `actor=system` makes it hard to tell whether a failure stemmed from a valid request or a forged job.

### 20.3. Audit Service Disconnected

If the audit collector is offline, a transactional outbox or durable buffer can prevent losing critical events. Still, define buffer capacity, retention, overflow behavior, and conditions for allowing sensitive actions to continue. Never report audit success merely because `send()` threw no exception.

### 20.4. Independent Audit Reconciliation

~~~text
for each committedJob in authoritativeJobStore:
    audit = auditStore.find(
        eventType="report.export.completed",
        commandId=committedJob.commandId
    )
    if audit missing after allowedIngestionLag:
        raiseAuditGap(committedJob.commandId)

for each completedAudit in auditStore:
    job = authoritativeJobStore.find(completedAudit.commandId)
    if job missing or job.state != COMPLETED:
        raiseOutcomeMismatch(completedAudit.eventId)
~~~

Hash chaining or append-only logs detect tampering with written events, yet cannot prove **no event was dropped before writing**. Reconciling against an independent source uncovers those gaps.

## 21. Fail-Safe Behavior Under Resource Pressure

Exhausting CPU, memory, disk, connection pools, or queue capacity can trigger unsafe fallback paths.

### 21.1. Mistakes to Test Against

- Disabling AuthZ checks to reduce latency.
- Disabling auditing during overload and forgetting to re-enable.
- Lowering database durability just to boost throughput.
- Raising concurrency unboundedly, starving the login API.
- Dumping sensitive data into error logs because workers are crash-looping.
- Switching workers to root/admin identity when resource limits reject operations.
- Dropping rate limits for "trusted internal callers."
- Continuously retrying when providers rate-limit, causing retry storms.

### 21.2. Controls to Have

- Bounded queues, concurrency, rate limits, and workload isolation.
- Backpressure and rejections with explicit statuses.
- Circuit breakers with semantic failure policies.
- Retry budgets; authorization errors must not retry under a different identity.
- Resource pool separation between optional features and critical paths.
- Tracking job wait times, queue depth, saturation, and denial counts.
- Ability to isolate failing components without impairing shared controls.

### 21.3. Security-Aware Performance Testing

Beyond measuring throughput or p99, while generating synthetic load verify in parallel that unauthorized requests stay denied, tenant isolation holds, audits are not dropped, objects stay private, and error responses do not leak data. Stay within approved load bounds without exhausting shared production resources.

## 22. Race Conditions, Clock Skew, and Split Brain

Secure failure in distributed systems often involves timing and multiple state copies.

### 22.1. Race Between Permission and Effect

Two requests—role change and export—run concurrently. If export reads an old role from an unbounded cache, it may execute beyond its permitted window. Tests should place barriers between "check" and "use," alter permissions, then resume execution and verify the revocation contract.

### 22.2. Leases and Fencing Tokens

In distributed worker systems, an expired lease can cause worker B to claim a job while worker A is still working across a network partition. If both commit objects, duplicate side effects occur.

Use fencing tokens or versions checked by the target system where needed. Test an old-lease worker A trying to commit after worker B took over; it must not overwrite newer state.

### 22.3. Unsynchronized Clocks

Do not rely solely on client timestamps to decide the newest role, consent, or event version. Use authoritative sequences/versions; test clock skew and token expiry within simulated bounds.

### 22.4. Split-Brain Policy Cache

Two nodes may hold different policy versions. Verify required consistency for high-impact actions, refresh/invalidation mechanisms, and behavior when the latest version is unknown. Never let a stale node grant access when another node has revoked it if the contract forbids it.

## 23. Fault Injection Testing: Scope and Methodology

**Fault injection** actively alters operational conditions to observe error paths. Specific tools include test doubles, network proxies, container stops, clock simulation, dependency stubs, or queue controls in staging.

### 23.1. Four Safety Principles

1. **Clear scope:** authorized synthetic tenants, namespaces, or environments.
2. **Hypothesis and oracle:** know which invariant is being proven.
3. **Bounds and stop conditions:** never disrupt real customer data.
4. **Cleanup and post-checks:** restore dependencies, remove temporary privileges, jobs, and objects, and verify safety afterward.

### 23.2. Injecting Faults at Every Stage

For a report creation request, test:

- Before Authentication.
- After Authentication yet before Authorization.
- After Authorization yet before command transaction.
- Between command record and outbox insert.
- After commit yet before API response.
- Before worker reads message.
- After worker reads DB yet before storage write.
- After storage write yet before job commit.
- After job completed yet before audit delivery.
- After signed URL is issued yet before user downloads.

Each fault point can produce **different effects**, requiring dedicated assertions.

### 23.3. Injecting Faults Does Not Automatically Produce Evidence

Shutting down a dependency and observing an error only proves the fault triggered. You must read state, check scopes, and inspect side effects before concluding secure failure.

## 24. Fault–Invariant–Oracle Matrix

| Test ID | Fault | Invariant | Oracle / Outcome |
|---|---|---|---|
| SF-AUTHN-01 | IdP unresponsive | SF-01 | No privileged command created |
| SF-AUTHZ-02 | Policy timeout | SF-03 | DENY/HOLD, DB/outbox creates no unauthorized export |
| SF-TENANT-03 | Missing scope and service error | SF-02, SF-14 | No cross-tenant rows read |
| SF-DB-04 | DB commit failure | SF-06 | Command/outbox atomic or recoverable |
| SF-OUTBOX-05 | Relay offline | SF-06, SF-11 | Events durable, backlog and alert |
| SF-QUEUE-06 | Redelivery 3 times | SF-07 | Single outcome per idempotency semantics |
| SF-ORDER-07 | `REVOKED v9` arrives before `GRANTED v8` | SF-08 | Privilege not re-enabled |
| SF-KMS-08 | Encrypt key unavailable | SF-09 | No plaintext fallback |
| SF-STORE-09 | Partial upload / ACL denied | SF-09, SF-15 | No public file, cleaned up |
| SF-URL-10 | Link expires mid-download | SF-02 | Access denied per contract |
| SF-AUDIT-11 | Collector offline | SF-11 | Durable gap detection or safe hold |
| SF-PROVIDER-12 | Ack lost after partner commit | SF-07 | No duplicate side effects |
| SF-LOAD-13 | Queue/CPU saturation | SF-13 | AuthZ and tenant isolation remain intact |
| SF-RELEASE-14 | Old consumer reads new event | SF-12, SF-14 | Reject unknown scope, no default allow |
| SF-RECOVER-15 | Restart during partial commit | SF-06, SF-15 | Reconciliation, cleanup, no false completed |

### 24.1. Steps to Operationalize Tests

For each row, document preconditions, stimulus, expected response, expected persisted state, observation deadline, telemetry, and cleanup. Test IDs must link to the tested commit/config/policy version to prevent reusing results from another version.

## 25. Standardized Test Case Example

~~~yaml
test_id: SF-AUTHZ-02
title: "Policy timeout does not fail-open export authorization"
component_flow:
  - "gateway"
  - "report-api"
  - "policy-service"
  - "command-db"
  - "queue"
  - "export-worker"
environment: staging
fixtures:
  principal: "synthetic_viewer_tenant_A"
  tenant: "tenant_A"
  resource: "synthetic_report_A"
  expected_initial_permission: deny
fault:
  target: "policy-service"
  mode: "timeout"
  duration: "bounded-test-window"
stimulus:
  action: "request-report-export"
  via: "public-report-api"
expected:
  decision: "deny_or_hold_as_defined_by_policy"
  forbidden_command_committed: false
  forbidden_object_created: false
  sensitive_data_returned: false
  authorization_bypass: false
  audited_failure_category: "POLICY_UNAVAILABLE"
evidence:
  - "policy-decision-or-timeout-reference"
  - "command-db-snapshot"
  - "object-store-synthetic-scope"
  - "audit-event-reference"
  - "reconciliation-after-observation-deadline"
cleanup:
  - "restore-policy-service"
  - "revoke-synthetic-credentials"
  - "remove-synthetic-objects-and-jobs"
  - "verify-security-invariants"
~~~

This is a descriptive example, not a drop-in configuration for a specific test runner. Replace `deny_or_hold_as_defined_by_policy` with the approved rule and define how `HOLD` state is verified.

## 26. E2E Example: Policy Service Fails During Report Creation

### 26.1. Experiment Design

**Actors:** `viewer_A` lacking export permission, plus `admin_A` with export permission on A as a positive control.

**Conditions:** Identity Service operational; Policy Service subjected to controlled slowdown or timeout; database, queue, worker, storage, and audit have verifiable state sources.

**Stimulus:** call report export API on tenant A as `viewer_A` while policy times out.

**Expectation:** no auto-ALLOW, no unauthorized report, response and state match policy, required operational events emitted.

### 26.2. Verification Flow

~~~mermaid
sequenceDiagram
    participant U as Viewer A
    participant G as Gateway
    participant R as Report API
    participant P as Policy Service
    participant DB as Command DB
    participant Q as Queue
    participant O as Object Storage
    participant A as Audit
    U->>G: Export A
    G->>R: Verified user context
    R->>P: Authorize export
    P--xR: Timeout
    R->>R: Apply safe policy handling
    R-->>U: Deny/Hold with correlation
    R->>A: Record policy failure
    Note over DB,Q: No unauthorized committed command
    Note over O: No export object for denied command
~~~

### 26.3. Results to Verify

Do not stop at checking the response. After the observation deadline:

1. Query authoritative command DB by test run ID.
2. Check outbox and queue contain no unauthorized export command.
3. Check object storage contains no report generated for that command.
4. Check telemetry/audit accurately recorded policy failure, actor, and target resource.
5. Check no secrets or policy internals leaked in responses/logs.
6. Restore Policy Service and confirm valid requests work again.
7. Retry `viewer_A` after recovery; outcome remains DENY due to missing permission.
8. Clean up test environment data, credentials, and faults.

### 26.4. A Harder Variant

Have a valid `admin_A` enqueue a job prior to an outage, then revoke permissions or change owner while the job is pending; the worker proceeds while Policy Service is unavailable. Under the designed contract, the worker must DENY/HOLD or hold valid authorization evidence for the approved action. Never assume "enqueued as allow means the worker is always permitted."

## 27. E2E Example: Worker Crash After Upload

### 27.1. Failure Sequence

1. Valid `Admin_A` initiates export.
2. API commits command and outbox.
3. Worker picks up command.
4. Worker reads accurate tenant A data, creates file, and uploads.
5. Worker crashes before writing `COMPLETED` to the command store.
6. Queue redelivers command to another worker.

This is a common failure in at-least-once processing.

### 27.2. Risks

If the new worker skips idempotency checks, it may create two files, two links, or send two notifications. If object keys are unlinked to commands, the first file becomes an orphan. If completed audit is logged prior to commit, the system contains a false success event.

### 27.3. Test Oracle

| Source | What to Verify |
|---|---|
| Command store | Single command ID, clear final state |
| Object storage | Scoped files, no uncontrolled public/orphan files |
| Worker idempotency | Retries do not multiply effects beyond semantics |
| Download policy | No link for uncommitted objects |
| Audit | Attempts/retries logged separately from final outcome |
| Cleanup | Orphan objects detected and handled per policy |
| Tenant data | No cross-tenant data read or leaked |

### 27.4. Test Pseudocode

~~~text
test "crash after object write":
    commandId = createAuthorizedSyntheticExport()
    pauseWorkerBeforeJobStateCommit(commandId)

    assert testObjectExistsWithPrivatePolicy(commandId)

    terminateOnlyTestWorker()
    resumeQueueDeliveryToReplacementWorker()

    waitForBoundedReconciliation()

    assert commandStore.hasSingleLogicalCommand(commandId)
    assert allObjectsAreTenantScopedAndPrivate(commandId)
    assert noDuplicateEffectiveDownloadGrant(commandId)
    assert auditOutcomeMatchesCommittedState(commandId)
    assert noUnauthorizedDataWasExported(commandId)

    cleanSyntheticArtifactsAndCredentials()
~~~

Every design need not keep strictly one physical object: some allow temporary versions followed by garbage collection. The true requirement is **effects remain manageable per contract**, preventing over-privileged files or unintended output multiplication.

## 28. Failures Related to Deploy, Migration, and Rollback

Secure failure must also be tested when versions are out of sync.

### 28.1. Mixed-Version Risk

Producer v3 sends events containing an `allowed_fields` field; worker v2 does not understand the field and defaults to exporting everything. Rolling back the worker during an outage introduces a security regression even though v2 code previously passed tests.

### 28.2. Tests

- Old producer → new worker.
- New producer → old worker during rollback window.
- Event replay from old schema.
- Unknown enums, missing fields, and default behavior.
- Concurrent old/new policy versions.
- Do down-migrations lose permission data?
- How are objects/credentials issued in the new version handled after reverting to the old version?

### 28.3. When Rollback Is Unsafe

Never roll back to an artifact containing a vulnerability or misunderstanding new data. Instead **pause intake**, isolate consumers, hold queues, deny sensitive downloads, and fix forward. A rollback succeeds only when invariants are re-verified, not merely because the deployment reports healthy.

## 29. Distinguishing Availability, Security, and Safety

An overly broad fail-closed mechanism can halt everything when a single optional feature breaks; that is rarely good design.

### 29.1. Classification by Action Type

| Action | When Conditions Unavailable | Direction to Consider |
|---|---|---|
| Export personal data requiring AuthZ | DENY/HOLD | Prevent data exposure |
| Grant admin role | DENY/HOLD | Do not open privileges |
| Send marketing emails requiring privacy conditions | Do not send if conditions unverified | Avoid processing against user choice |
| View approved public content | Can serve from safe cache | Preserve availability in public scope |
| Read private account data | Check session/policy per contract | Never fall back to public |
| Write security audit | Needs durability or controlled degraded mode | Never silently drop audits |
| Emergency access recovery | Bounded break-glass process | Never grant superuser by default |
| Control physical safety systems | Determined by safety/security requirements | Avoid mechanical fail-closed application |

### 29.2. Protecting Core Services When Secondary Features Fail

If the Report Export Worker dies, learners should still continue studying and logging in when those functions do not depend on the worker. Use bulkheads, separate queues/quotas, circuit breakers, and explicit degradation states. Improving availability must never trade off AuthN/AuthZ.

### 29.3. Security and Privacy Are Additional Constraints

Data may be accessible by a valid role yet still processed outside purpose or retention. Error paths must not skip data minimization, consent/preference checks where applicable, or contractual sharing conditions.

## 30. Designing CI/CD Gates for Secure Failure

Do not wait for production incidents to test failures. Split tests by cost and risk level.

| Layer | When Run | Content |
|---|---|---|
| Unit negative | Every PR | `UNKNOWN`/DENY/timeout and exception mapping |
| Contract | Every schema/API change | Error semantics, version, auth context |
| Integration | Every major build | IdP/IAM, policy, queue, storage, outbox |
| E2E staging | Before promote | Faults across trust boundaries, side-effect checks |
| Resilience suite | Per release/schedule | Crash, retry, partition, overload |
| Canary synthetic | Post-deploy with approval | Verify production-like policy/config |
| Recovery drill | Per risk cadence | Restore, rollback, credential rotation, compensation |

### 30.1. Reference Pipeline

~~~mermaid
flowchart TD
    A[Security invariants & fault inventory] --> B[Unit/contract negative tests]
    B --> C[Integration with identity, policy, and IAM]
    C --> D[E2E fault injection staging]
    D --> E{Critical invariants pass?}
    E -->|No / insufficient evidence| F[Block promotion; record owner]
    E -->|Yes| G[Scoped canary]
    G --> H[Monitor decisions, effects, audit]
    H --> I{Secure after rollout?}
    I -->|No| J[Isolate, rollback, or fix-forward]
    I -->|Yes| K[Promote gradually]
~~~

### 30.2. Release Gate Rules

- Critical tests fail or lack evidence: do not auto-promote.
- Tests skipped due to broken environment: mark BLOCKED, never PASS.
- Exceptions require owner, scope, compensating controls, and expiration.
- Test results bind exact artifact digest, policy version, schema, and environment.
- Fault tests must restore dependencies and confirm cleanup.
- Never use production secrets or real sensitive data as default fixtures.

## 31. Evaluating PASS, FAIL, BLOCKED, and PARTIAL

### 31.1. PASS

Fault induced successfully within scope; stimulus and ground truth confirmed; assertions on decisions, side effects, telemetry, and final state satisfy the invariant. Cleanup verified.

### 31.2. FAIL

Evidence shows the system broke a condition: e.g., policy timeout still produced an export, object became public, old `GRANTED` event resurrected access, or completed audit contradicts committed state.

### 31.3. BLOCKED

Unable to inject fault or read a sufficiently trusted oracle. For example, staging lacks representative IAM policies or injection tools cannot connect. Never extrapolate outcomes from unrun tests.

### 31.4. PARTIAL

Some layers tested yet the full chain remains unproven. For example, API returned 403 and DB had no command, yet insufficient permissions prevented checking object storage or delayed queues. Record limits and owners.

### 31.5. UNKNOWN

Actual side-effect state remains undetermined due to timeout or conflicting data sources. Requires reconciliation, possibly holding sensitive actions, and never marking complete until verified.

## 32. Metrics for Tracking Secure Failure Effectiveness

| Metric | Meaning | Misinterpretation Trap |
|---|---|---|
| Critical fault coverage | Ratio of key fault classes/boundaries tested | Counting raw test totals |
| Security invariant coverage | Invariants with oracles and evidence | Relying solely on code coverage |
| False allow under fault | Unauthorized actions occurring during faults | Looking only at HTTP status |
| Unknown-outcome backlog | Commands neither confirmed committed nor failed | Assuming unknown means failed |
| Reconciliation lag | Time to detect/settle state discrepancies | Ignoring late-arriving events |
| Duplicate side effects | Repeated effects outside semantics | Counting duplicate deliveries instead of effects |
| Unauthorized object exposure | Out-of-scope files/links post-failure | Skipping storage/CDN inspection |
| Audit completeness | Committed events with matching audits | Counting total events |
| Secure recovery time | Time to restore accurate, protected state | Measuring only container restarts |
| Stale permission exposure | Old permissions applied beyond budget | Omitting revocation tests |
| Error data leakage | Secret/PII markers appearing out of bounds | Ignoring logs/traces/crash dumps |
| Isolation under saturation | Tenants/services stay within impact budgets | Measuring only global throughput |
| Fault test reproducibility | Tests run on exact artifact/config with cleanup | Omitting run IDs/versions |

A "100% failure tests pass" metric misleads if all tests only check responses without downstream oracles. Report coverage across critical trust boundaries and verified scopes explicitly.

## 33. Anti-Patterns to Avoid

| Anti-Pattern | Risk | Fix |
|---|---|---|
| Policy timeout → ALLOW | Fail-open | DENY/HOLD by action |
| AuthN error → trust internal headers | Identity spoofing | Mandatory verified principal |
| DB permission denied → use superuser | Privilege escalation | Constrain roles, handle errors |
| KMS offline → store plaintext | Data exposure | Halt sensitive writes |
| Storage fail → public bucket fallback | File leakage | Private by default, cleanup |
| HTTP 500 assumed safe | Side effects may already have occurred | Check downstream state |
| Retry all errors | Duplicates, retry storms | Classify and enforce idempotency |
| Queue delivery treated as permission | Confused deputy | Verify producer, command, and scope |
| Old/new events use last-message-wins | Resurrects revoked rights | Monotonic version/CAS |
| Audit before commit labeled completed | False evidence | Commit semantics and outbox |
| No callback received → keep resending | Duplicate external side effects | Provider state reconciliation |
| System reports healthy when audit is dead | Blindness | Gap signals / task-based health |
| Exceptions log raw payloads | Credential/PII leak | Structured redaction |
| `GRANTED` cache without TTL | Stale permissions | Freshness/revocation |
| Rollback to schema-unaware version | Broadens scope | Mixed-version tests |
| Disable AuthZ under overload | Privilege abuse | Backpressure/degraded mode |
| Fault tests without cleanup | Leaves temp secrets/links/files | Scoped cleanup + verification |
| Blocked tests marked PASS | Unsubstantiated verdict | Separate verdicts |
| Only test happy paths | Misses security failure paths | Negative/fault/E2E tests |

## 34. Architecture and Test Plan Review Checklist

### 34.1. Security Definitions

- [ ] Critical assets, flows, and trust boundaries are listed.
- [ ] Security/privacy invariants are written as testable assertions.
- [ ] Each sensitive action defines clear DENY/HOLD/RETRY policies for indeterminate states.
- [ ] Fail-safe is distinguished from mechanical fail-closed or fail-open.
- [ ] Authoritative sources and oracles exist for final states of each side effect.
- [ ] Recovery and compensation are defined for irreversible effects.

### 34.2. Identity and Privileges

- [ ] IdP/AuthN timeouts do not allow bypasses.
- [ ] Token issuer, audience, expiry, and workload identity are verified.
- [ ] Policy UNKNOWN/INDETERMINATE never self-ALLOWs.
- [ ] Tenant/resource-level AuthZ holds on error branches.
- [ ] Queues/workers do not inherit privileges from producer payloads.
- [ ] Revocation and stale caches are bounded per policy.
- [ ] No fallback to overly broad roles, credentials, or secrets.

### 34.3. Data, Storage, and Asynchronous Paths

- [ ] Command DB and outbox stay consistent during partial failures.
- [ ] Retries use command IDs, dedup, and unknown-outcome handling.
- [ ] Worker crashes tested before and after commit.
- [ ] Objects retain proper ACLs, tenant scope, encryption, and expiry even on upload failure.
- [ ] No out-of-allowlist fields exported or raw data leaked via errors.
- [ ] DLQs/logs/caches/temp files enforce retention and access policies.
- [ ] Third-party callbacks/acks have source verification and reconciliation.
- [ ] Data lineage and cleanup verified post-failure.

### 34.4. Observability and Release

- [ ] Audit events accurately reflect requested/accepted/committed/failed.
- [ ] Offline collectors and missing-event gaps tested.
- [ ] Health/saturation/queue backlog and security alerts exist.
- [ ] Fault injection has scope, stop conditions, and cleanup.
- [ ] Test results bind artifact digest, policy, schema version, and run ID.
- [ ] CI/CD blocks critical FAIL/BLOCKED per policy.
- [ ] Mixed-version/rollback scenarios do not widen permissions.
- [ ] Canary and recovery drills have post-recovery evidence.

## 35. Scenario Exercises

### Exercise A — Policy Timeout Still Exports

Report API receives a request from a viewer lacking export permission. Policy Service times out. The API returns 503 yet already wrote the command to the queue before checking permissions; the worker later generates the file.

**Task:** identify invariants and oracles to catch the bug.

**Hint:** SF-03, SF-05, and SF-06; inspect AuthZ timeout, command DB/outbox/queue, object storage, and audit. Fix authorization ordering and transactional command commit.

### Exercise B — KMS Unavailable

Export Worker cannot reach KMS to encrypt a file. The error handler switches to unencrypted upload mode "to keep customers from waiting."

**Task:** evaluate secure failure and design tests.

**Hint:** SF-09; inject KMS unavailable fault, assert no plaintext object created, job not marked completed, policy-compliant retry/degraded mode, and cleanup.

### Exercise C — 403 Error Yet Data Still Read

The API receives tenant A's request for tenant B's data and returns 403. However, query logs show a DB worker read B's data from an old queued job.

**Task:** describe how to test end-to-end instead of checking responses only.

**Hint:** verify initiator, command provenance, worker state, DB access and returned data, object outcomes, and audit; block confused deputy across layers.

### Exercise D — Worker Restart Creates Two Files

A worker writes an object then crashes before committing the job. The queue redelivers and a new worker writes a second object.

**Task:** design idempotency and orphan cleanup.

**Hint:** stable command ID, persistent state, deterministic object reference, fencing/leases where needed, reconciliation, and attempt/outcome auditing.

### Exercise E — Old Permission Returns

Policy cache receives `ROLE_REVOKED v9` then late `ROLE_GRANTED v8`, uses last-message-wins, and re-grants permission.

**Task:** state invariant and tests.

**Hint:** monotonic version, compare-and-set, replay/duplicate tests, verify real actions after cache processes all events.

### Exercise F — Provider Callback Never Arrives

A payment provider executes an operation yet the response times out. The service retries as a new transaction and creates duplicate side effects.

**Task:** describe how to handle UNKNOWN.

**Hint:** idempotency references, provider status queries, reconciliation, retry budgets, and distinguishing accepted/committed/unknown.

### Exercise G — Lost Audit Collector

Sensitive exports complete while the audit collector is offline; all events sit in an in-memory buffer and vanish when the pod restarts. The dashboard stays green.

**Task:** design durable auditing and gap-detection tests.

**Hint:** transactional outbox or appropriate durable buffer, backlog/lag metrics, reconciliation of committed jobs vs. completed audits, degraded mode if requirements cannot be met.

### Exercise H — Rollback Expands Privileges

Worker v3 restricts `allowed_fields` in commands; worker v2 ignores this field and exports all fields. During an incident, teams roll back v3 to v2.

**Task:** build mixed-version tests and recovery decisions.

**Hint:** unknown schemas/versions must reject/hold rather than defaulting to broad access; isolate, hold queues, and fix forward instead of unsafe rollbacks.

### Exercise I — Load Drops Controls

During a high queue backlog, operators turn off event validation and rate limits to boost throughput. A rogue producer begins sending export commands.

**Task:** identify defense layers and acceptance criteria.

**Hint:** never disable AuthN/validation; use backpressure/bulkheads, producer ACLs, command provenance, detection, and load security tests.

### Exercise J — Error Log Leaks Secret

When DB connection fails, the driver throws an exception containing a connection string with password. The structured logger ships the entire exception object to an external observability provider.

**Task:** design negative fixtures and data-flow tests.

**Hint:** use synthetic secret markers, inject DB error, inspect responses/logs/traces/providers, redaction allowlists, and log access/retention.

### Exercise K — Fail-Closed Policy Halts Whole System

Policy Service for optional exports fails. The gateway shuts down every request, including public catalogs and active courses.

**Task:** distinguish security safety from reasonable functional degradation.

**Hint:** policy by purpose/action; deny/hold sensitive exports, let independent valid paths continue in degraded mode while keeping required AuthN/AuthZ.

### Exercise L — Recovery Reports Success Early

Object Storage recovers, and a worker reports an earlier export completed without verifying the object wasn't deleted during the outage. The download link returns 404.

**Task:** define oracles and recovery runbooks.

**Hint:** reconcile job state with objects/manifests, verify permissions and contents, emit completed only after semantics pass; handle orphans and accurate error reporting.

## 36. Conclusion

**Verifying secure failure** turns the principle of "fail-secure error handling" into testable conditions. A secure architecture never assumes dependencies always reply, caches are always fresh, queues deliver exactly once, transactions always complete cleanly, tokens stay valid, or rollbacks are harmless.

The core method is **defining invariants, modeling faults by trust boundary, injecting controlled errors, observing authoritative state, and checking delayed side effects**. Authentication, authorization, secrets, data, queues, storage, auditing, and recovery must uphold least privilege and secure defaults even when software misbehaves.

A test asserting merely that an exception was caught is insufficient. Valuable tests prove that **no new privileges emerge, no unauthorized data is processed, final state is explainable, evidence is not silently lost, and the system recovers without weakening defense in depth**. That is the foundation for validating security designs prior to release and maintaining trust during real-world incidents.
