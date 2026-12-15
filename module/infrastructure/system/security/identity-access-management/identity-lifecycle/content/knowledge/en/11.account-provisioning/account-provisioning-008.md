# Provisioning Failure in IAM Identity Lifecycle Management

## 1. What Is Provisioning Failure?

**Account provisioning** is the process of creating, linking, updating, or granting permissions to accounts across one or more target systems based on valid identities and access decisions. In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, provisioning connects **Joiner–Mover–Leaver (JML)** events with **identity sources, IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing, and reducing residual access**.

**Provisioning failure** occurs when the requested outcome at a target system **fails to reach the desired state** within the defined scope and timeframe. A request may be rejected immediately, fail mid-execution, get stuck in a queue, or return a success response while actual state remains wrong.

For example: HRIS emits a new-hire event. IAM creates the IdP account and syncs user details to a SaaS app, yet assigning the access-granting group fails. The user has an account and signs in via SSO, yet **cannot perform their job** due to missing app rights. Conversely, when an employee leaves, IAM might successfully lock IdP sign-in yet fail to revoke a local account in a legacy app. This failure is especially dangerous because **residual access** may remain active.

The core point is distinguishing **command sent**, **target acknowledged**, **target executed**, and **target accurately reconciled**. Never rely solely on an HTTP success message, a job marked `DONE`, or a confirmation email to conclude provisioning succeeded end to end.

### States That Must Be Distinguished

| State | Meaning | Can It Be Considered Complete? |
|---|---|---|
| **Requested** | Request exists from business workflow | Not yet |
| **Validated** | Source, subject, policy, and request are valid | Not yet |
| **Dispatched** | Request sent to connector or target API | Not yet |
| **Acknowledged** | Target system confirmed receipt/response | Not necessarily |
| **Applied** | Target system reported change applied | Needs risk-based verification |
| **Verified** | Readback/reconciliation confirms actual state meets desired | Yes, for the checked item |
| **Retryable failure** | Error safely recoverable via retry | Not yet |
| **Permanent/policy failure** | Request or policy needs correction; do not retry verbatim | Not yet |
| **Partially completed** | Some targets or steps succeeded, others failed | Not fully complete |

One workflow may contain multiple items in different states. Thus, **separate state tracking per account, group, permission, credential, and target system** is essential.

## 2. At Which Layers Can Provisioning Fail?

A provisioning workflow typically traverses several components. Failures at each layer require different remediation.

~~~mermaid
flowchart TD
    H[HRIS / contractor management / identity source] --> E[Joiner / Mover / Leaver event]
    E --> V[IAM / IGA: verify and correlate identity]
    V --> P[RBAC / ABAC / approval / SoD]
    P --> O[Orchestrator: provisioning plan]
    O --> IDP[IdP / directory]
    O --> SCIM[SCIM / API connector]
    O --> LEGACY[Legacy app / manual ticket]
    IDP --> R[Readback / account reconciliation]
    SCIM --> R
    LEGACY --> R
    R --> D{Actual meets goal?}
    D -->|Yes| PASS[Verified / item complete]
    D -->|No| F[Classify error / retry / alert]
    F --> O
~~~

| Failure Layer | Example Scenario | Impact |
|---|---|---|
| **Identity source** | HRIS fails to send event or has wrong staff data | Workflow fails to run or runs on wrong person |
| **Identity resolution** | Cannot find user key; duplicate email | May create duplicate/wrong accounts or fail creation |
| **Access policy** | Wrong role mapping, missing approval, SoD conflict | Needed rights ungranted or rightly denied by policy |
| **Orchestrator** | Out-of-order events, lost jobs, timeouts, deadlocks | Workflow state stuck or misrecorded |
| **Connectivity/auth** | Expired SCIM token, missing API scope, TLS error | Cannot reach or lacks permission to edit target |
| **Schema/data** | Missing required field, unsupported attribute, conflicting value | API rejects or syncs wrong data |
| **Target system** | Rate limits, unavailability, unexpected format checks | Delayed or failed updates |
| **Entitlements** | User created yet missing groups, licenses, roles | Account exists yet fails business needs |
| **Reconciliation** | Success response yet readback shows differing state | Drift persists undetected by monitoring |
| **Manual/legacy** | Ticket unclaimed, no account-lock confirmation | No closure evidence |

Not every error is a security incident. A request denied due to **SoD** or missing privilege approval shows **controls working properly**. The requirement is for the workflow to represent and report that state accurately.

## 3. Common Symptoms of Provisioning Failures

### 3.1. Failure to Create Account

For instance, the connector receives a user creation request missing required attributes or violating target naming rules. Result: the account does not exist. If the upstream system still marks "created", the user hits login errors in the application.

### 3.2. Account Created Yet Lacking Permissions

SCIM may create a **User** successfully while updating **Groups** or roles via a separate API fails. This is a **partial failure**. Checking only user existence is insufficient; actual entitlements must be read back.

### 3.3. Multiple Accounts Created for One Identity

A request times out after the target already succeeded. Lacking idempotency, the orchestrator resends **POST create account** and creates a duplicate. With broken account linkage, subsequent Mover/Leaver runs may miss an account still holding access.

### 3.4. Updates Overwritten by Stale Events

An employee transfers from role A to role B; a job updating A arrives late and reapplies old permissions. This causes **privilege accumulation** or wrong access. Never solve this merely by retrying endlessly; check source versions and current state.

### 3.5. Incomplete Revocation or Misleading Responses

Leaver locks the IdP successfully, yet app refresh tokens, API keys, local accounts, or VPN sessions remain. If orchestration records status solely from the IdP, **residual access** is hidden. This warrants higher security priority than normal grant delays.

### 3.6. Ownership / Handover Failures

A departed person's account owns repositories, dashboards, scheduled jobs, or a service account. Deleting the account before handover breaks resource ownership; skipping this step and leaving old access intact creates security risks. Treat **owner/resource lifecycle** as an explicit work item.

## 4. Classifying Errors: Transient, Permanent, and Policy Conflicts

Accurate classification determines whether to **retry**, **fix data**, **request approval**, or **urgently block access**.

| Error Category | Indicators | Handling Approach |
|---|---|---|
| **Transient/network** | Timeout, connection reset, DNS/temporary outage | Retry with backoff; verify target state before re-creating |
| **Throttling/quota** | Rate limit or quota exceeded | Wait per server signal, throttle down, shed load |
| **Authentication to target** | Connector credentials expired or invalid | Restore credentials in secret manager; alert owner |
| **Authorization to target** | Connector lacks user/group write scope | Fix scope/rights via approval; never self-elevate |
| **Validation/schema** | Missing field, wrong type, target rejects attribute | Fix mapping/source; do not retry verbatim |
| **Conflict** | Duplicate identifier, account already exists, version mismatch | Look up and reconcile exact entity; avoid duplicates |
| **Policy/business** | Approval denied, SoD conflict | Retain pending/denied state; do not bypass policy |
| **Unsupported capability** | Connector lacks PATCH, nested groups, or specific entitlement | Choose suitable integration or controlled manual process |
| **Partial success** | User created yet groups or tokens unhandled | Continue by per-step state; reconcile each permission |
| **Unknown outcome** | Request timed out after send; unsure if target changed | **Read-after-timeout** before retrying non-idempotent ops |

An **unknown-outcome** error must not immediately be labelled a **permanent failure**. The target may have processed it while the response was lost. Conversely, a 2xx response does not guarantee downstream steps reached the needed state.

### Triage Rules

- **Safe to retry:** transient infrastructure errors, provided each retry causes no wrong side effects.
- **Fix before retrying:** schema errors, duplicate IDs, missing connector rights, policy denials.
- **Inspect before redoing:** timeouts/unknown outcomes, late events, inconsistent results.
- **Handle urgently:** active access post-Leaver or sensitive privileges granted out of policy.

## 5. Common Errors with SCIM 2.0 and HTTP APIs

**SCIM** (*System for Cross-domain Identity Management*) is a standard protocol supporting management of objects like **User** and **Group** between provisioning clients and service providers. SCIM does not define all app entitlements, replace RBAC/ABAC policies, or guarantee every service supports all capabilities identically.

Every connector must verify **schema**, endpoint capabilities, and status interpretation of the target application. The table below illustrates common HTTP response groups in SCIM/API integrations; read error bodies and actual docs to pinpoint causes.

| Response | Common Meaning | Approach |
|---|---|---|
| **400 Bad Request** | Invalid payload, filter, path, value, or schema | Review validation and mapping; do not retry verbatim |
| **401 Unauthorized** | Client API authentication failed | Inspect connector credentials/tokens, auth configuration |
| **403 Forbidden** | Client lacks permission for the operation | Check target scopes/roles, connector grant process |
| **404 Not Found** | Object or endpoint not found | Reconcile external ID/target ID; detect deleted account or wrong route |
| **409 Conflict** | State conflict or uniqueness constraint | Locate matching account, reconcile data, avoid duplicates |
| **412 Precondition Failed** | ETag/If-Match version condition no longer valid | Read back latest version and recalculate change |
| **429 Too Many Requests** | Target rate limit hit | Backoff and honor `Retry-After` if returned |
| **5xx** | Target system or gateway failure | Bounded retry, monitor post-error state, and escalate |

**Not all 4xx responses share the same semantics**, and non-SCIM APIs may return different codes. Notably, 404 can be a valid result when revocation already happened earlier; yet never mark SUCCESS without confirming the right account, scope, and target state.

### Example: SCIM PATCH Status Update

Illustrative request body updating a User's **active** attribute:

~~~json
{
  "schemas": [
    "urn:ietf:params:scim:api:messages:2.0:PatchOp"
  ],
  "Operations": [
    {
      "op": "Replace",
      "path": "active",
      "value": false
    }
  ]
}
~~~

This illustrates the **change payload**, not a complete transaction. The target must support the endpoint and attribute, and the client must supply a valid object identifier and credentials. Services handle **active=false**, sessions, tokens, and data deletion differently. **Deactivating an account does not automatically invalidate all sessions/tokens.**

### Example: Duplicate User Creation

An account already exists by external identifier, yet the orchestrator failed to persist the target ID. Sending another POST to create User can yield **409 Conflict** or create a near-duplicate account if target constraints are loose. The fix is to **query and verify the existing account** via trusted linkage keys, updating only once proven to be the same subject; never treat matching email as sole proof.

## 6. Root Causes: Bad Identity and Permission Data

Provisioning failures do not always live in the API. **Source data, identity relationships, and access policies** are frequently the root of discrepancies.

### 6.1. Unstable Identity Keys

Names, emails, and usernames can change. When users change names or rehire, email-only connectors can wrongly create new accounts or attach to the wrong one. Maintain a **durable identity ID**, **source identity ↔ target account ID** mapping records, and valid duplicate-resolution procedures.

### 6.2. Missing Target-Required Attributes

Target apps may require values absent from HRIS, such as location codes or catalog unit names. If mappings invent wrong defaults, accounts get created with wrong permissions. **Validate attribute completeness and provenance before sending.**

### 6.3. Divergent Role Mappings Across Applications

One IAM role may map to multiple groups/entitlements across SaaS, databases, and cloud. If one system renames a role or requires a license, provisioning may fail even while other steps succeed. Version policies/mappings and track **requested – granted – verified** access.

### 6.4. Missing Approvals or SoD Conflicts

Requested permissions may exceed baseline and require approval. On a **Segregation of Duties (SoD)** conflict, rejection is desirable. Workflows must not silently downgrade requests while reporting "all permissions granted", nor escalate connector privileges to bypass policy.

### 6.5. Data Changed Before Job Ran

A Joiner job was queued before the start date, yet the hire later changed departments or rescinded. By execution time, old info is stale. Reconcile against **latest source version and current status immediately before high-impact operations**.

## 7. Partial Failures and Consistency Issues

Cross-system provisioning is typically a **distributed workflow**, not a single ACID transaction. One step can succeed while another fails.

Example from one Joiner request:

| Component | State | Consequence |
|---|---|---|
| IdP user | **Verified** | Central identity object exists |
| Mandatory MFA enrollment | **Pending** | Not yet eligible to open certain access |
| SaaS User | **Verified** | Application account exists |
| SaaS Group | **Failed** | Lacks functional permissions yet |
| VPN role | **Not requested** | Not in baseline, not an error |
| Overall workflow | **Partially completed** | Cannot declare ready for work |

A recovery strategy must preserve **valid completed steps**, retry or compensate missing steps by risk, and avoid accidentally deleting needed data.

### When Is Compensation Needed?

If a new account was created yet mandatory proofing/approval is rejected, **temporarily locking or revoking the account** may be needed to prevent unintended access paths. Yet when an app temporarily fails group assignment, **deleting and re-creating the whole user** can lose data, create duplicates, or break links. Compensation rules must match **operation type, target state, and business needs**.

### Key Invariants

1. Never open permissions higher than endorsed by policies and approvals.
2. Never accept a **Mover** adding new rights while silently skipping removal of sensitive old rights.
3. Never mark **Leaver closed** while scoped access paths remain unverified and unhandled.
4. Never link a user to a target account solely on mutable/collidable attributes.
5. Never let a stale event or auto-retry **reactivate** a Leaver account.
6. Never treat account existence as full proof of accurate entitlements.

## 8. Safe Retries: Idempotency, Backoff, and Budgets

Retries recover transient failures yet risk duplicates or data overwrites if carelessly designed.

### Idempotency

**Idempotency** means executing an identical request with the same intent produces no erroneous extra outcomes. For instance, re-running a command to **ensure user belongs to group A** must not insert duplicate memberships or strip other rights.

To achieve this, persist:

- **Event/workflow ID** and source data version.
- **Stable subject identifier** alongside verified target IDs.
- **Operation ID** per target, action type, and entitlement object.
- Latest **desired** and **observed** states, with readback timestamp.
- Retry outcomes, attempt counts, last error, and next attempt time.

For **POST create user**, never assume the API deduplicates automatically. A post-send timeout must trigger **readback/lookup before sending a new create**. If the target supports idempotency keys, follow its API contract; never guess which endpoints support them.

### Exponential Backoff and Jitter

For transient errors, apply increasing waits plus randomness:

~~~text
delay = min(maxDelay, baseDelay * 2^attempt)
delay = random(0, delay)   # full jitter, illustrative
~~~

There is no universal wait interval for all APIs. Honor **Retry-After** when returned, cap retries, and avoid exhausting quotas under concurrent workers.

### Do Not Retry Mechanically

- **400/schema invalid:** requires data or mapping fixes.
- **403/insufficient permission:** requires connector permission control and approval; retrying creates no rights.
- **409/duplicate identity:** requires entity resolution.
- **412/version conflict:** read current version before recalculating operation.
- **429/5xx:** retry with backoff and monitoring, yet verify uncertain results.
- **Policy denied:** retain denied/pending-approval state; do not bypass.

When thresholds are exceeded, move jobs to a **dead-letter queue (DLQ)** or owned ticket. A DLQ is for tracking and handling, **not a place to abandon errors indefinitely**.

## 9. Event Ordering and Preventing Re-Grant of Revoked Access

Joiner–Mover–Leaver produces state transitions over time. Event buses do not always guarantee every connector receives events in order.

Example:

1. HRIS records an employee role change **Mover v18**.
2. An hour later, HRIS records **Leaver v19**.
3. Connector processes Leaver v19 first, disabling the account.
4. Mover v18 job arrives late and executes **active=true** to apply new roles.

Without version checks, the stale job can **reopen a blocked account**.

### Prevention Rules

- Use **monotonically increasing versions per source record/relationship** when possible.
- Check **current source state** before activating or granting new rights.
- Do not use receiver clock timestamps as the sole business ordering.
- Apply **fencing** so jobs with older versions cannot overwrite newer versions.
- Once Leaver takes effect, access-blocking policy must take proper precedence over stale grant jobs.
- When HR rescinds/edits a decision, use a controlled workflow; never restore all rights simply because a new event appeared.

~~~mermaid
sequenceDiagram
    participant H as HRIS
    participant O as IAM Orchestrator
    participant C as Connector
    participant A as Application
    H->>O: Mover v18
    H->>O: Leaver v19
    O->>C: Deactivate v19
    C->>A: Disable
    A-->>O: Verified inactive
    O->>C: Late Mover v18 job arrives
    C->>O: Check version and source state
    O-->>C: Reject v18 as stale
    Note over C,A: Do not reactivate account
~~~

This is the cardinal principle when handling long-retrying provisioning failures: **recovering a failed job must never reverse a newer lifecycle decision**.

## 10. Reconciliation: Checking Actual State Instead of Trusting Responses

**Reconciliation** compares IAM/policy **desired state** against **observed state** read from each target system.

For example, a user should belong to two groups in an app, yet readback returns only one:

~~~text
desired:
  active: true
  groups: [APP_READER, APP_APPROVER]

observed:
  active: true
  groups: [APP_READER]

difference:
  missing: [APP_APPROVER]
  unexpected: []
~~~

Discrepancies must become **findings with an owner and deadline**, not hidden in debug logs. If `APP_APPROVER` lacks approval, **desired state must be recalculated** per policy rather than granted just because it appeared in an old plan.

### Reconciliation Steps

1. Read current identity and employment relationship state from the authoritative source.
2. Compute **required** accounts, groups, and permissions from policies, valid exceptions, expirations, and approvals.
3. Read **existing** accounts, entitlements, and credentials from the target system.
4. Compare to detect **missing account**, **missing entitlement**, **unexpected account**, **unexpected entitlement**, and **stale credentials**.
5. Prioritize discrepancies by risk; unexpected rights or active Leaver access must escalate fast.
6. Execute changes or open tickets and **re-verify via readback**.
7. Record final outcome, open exceptions, and observation limits (e.g., API lacks a session list).

**Not every system allows reading back all permissions**, especially legacy apps. When direct verification is impossible, use an approved alternative evidence mechanism (reviewed ticket, system owner report, authorized permission test) and explicitly note confidence levels.

### Distinguishing Inconsistency from Propagation Delay

A target system may update asynchronously. Briefly, readback may not reflect a just-written change. Establish a **consistency window** per connector traits, perform bounded re-checks, and never declare permanent success while state remains wrong past the window.

## 11. Runbook for Handling Provisioning Incidents

A good runbook helps on-call responders know what to check without mis-granting rights or deleting wrong data.

### Step 1 — Confirm Impact and Priority

- Is this a **Joiner lacking work access**, **Mover retaining old access**, or **Leaver unrevoked**?
- Is the target system sensitive or are privileged rights involved?
- Is an unexpected actual access path still active?
- Does it affect one person, a group, or the entire connector?

**Leaver retaining access** and **out-of-policy granted privileges** usually take higher priority than routine Joiner permission delays.

### Step 2 — Gather Exact Evidence

Look up by **person/subject ID, relationship ID, workflow ID, connector, target account ID, operation ID, correlation ID**. Inspect redacted request/response payloads, error codes, retry counts, and timestamps. Never search accounts solely by name/email and immediately mutate them.

### Step 3 — Verify Current Desired State

Cross-check HRIS or authoritative source, policy/role mappings, approvals, and latest version. If the job is stale, cancel or replace with a new job; do not replay old requests.

### Step 4 — Read Back Target System

Confirm whether the account exists, active state, direct groups/roles, related tokens/credentials, and inspectable permissions. On timeouts, readback is especially critical before creating an account again.

### Step 5 — Choose Remediation

| Conclusion | Action |
|---|---|
| Transient network/API error | Retry with backoff, caps, post-retry check |
| Wrong mapping/attribute | Fix source data or mapping; create new versioned job |
| Expired connector token | Update via secret manager per authority; retry |
| Insufficient connector rights | Request needed scope; do not expand arbitrarily |
| Target account already exists | Verify linkage and use appropriate update operation |
| Partial failure | Remediate only failing items; keep valid achievements |
| Leaver cannot be disabled | Block at independent layers if available; alert Security; handle urgently |
| Unknown outcome | Investigate state; avoid replaying dangerous operations |

### Step 6 — Verify and Close

After fixing, read back target state and compare with desired state. Record **who acted, what operation, when, before/after state, and what evidence**. If exceptions remain, keep **PARTIAL/OPEN**, owner, deadline, and mitigations; never close a ticket citing "command sent".

## 12. Joiner, Mover, and Leaver: Different Impacts and Priorities

| Event | What Can Provisioning Failure Cause? | Priority Handling |
|---|---|---|
| **Joiner** | Account uncreated, MFA unenrolled, missing baseline rights | Check identity proofing and source data; re-create/sync once valid |
| **Mover** | Missing new rights; old rights remain; SoD conflict | Recalculate diff, revoke invalid old rights, then grant policy-compliant new ones |
| **Leaver** | Invalid accounts, sessions, tokens, or rights remain active | Prioritize blocking access and per-system reconciliation; open incident as needed |
| **Rejoiner** | Accidentally restoring revoked rights, linking wrong old account | Verify new relationship, compute fresh rights, govern account linking |
| **Contract expiration** | Missing HRIS event causes indefinite access | Use authoritative contract expiration, owner, and approved duration |

### Failed Joiner

If provisioning is incomplete, clearly communicate **"account/application X is pending"** instead of instructing users to bypass policy. Never clone a colleague's permissions as a shortcut if that colleague's set includes exceptions or temporary rights.

### Failed Mover

**Movers routinely create privilege accumulation risks.** Transferring from Sales to Finance, IAM may grant Finance access successfully yet fail to revoke CRM data export. The workflow must surface the **old-permission revocation error**, check SoD, and prioritize reducing out-of-scope access. Granting new access while logging `SUCCESS` is semantically wrong.

### Failed Leaver

If the IdP is locked yet a legacy SaaS lacks SCIM, use custom APIs or manual tickets with **assigned handler, SLA, and target confirmation**. Check personal tokens, local accounts, VPN, cloud keys, privileged groups, and service accounts whose credentials the departed person might know.

**Do not treat cutting off SSO sign-in as proof that sessions, API keys, or direct target permissions are destroyed.** If a critical access path cannot be revoked immediately, consider authorized mitigations at network/gateway layers, secret rotation, or disabling integrations.

## 13. Non-Human Identities and Special Provisioning Failures

**Service accounts, device accounts, bots, CI/CD identities, and workload identities** also have creation, authorization, credential rotation, and revocation lifecycles. They generally lack email logins or employee-style identity proofing.

Failures to watch for:

- **Invalid owner:** employee went Leaver yet service account keeps an individual owner and high privileges.
- **Unrotatable credentials:** secrets expire or leak, breaking apps or keeping stale credentials too long.
- **Workload redeploy:** pods/VMs change IDs while policies/roles stay bound to old identifiers.
- **Connector service account:** connector token expires, failing bulk user provisioning requests.
- **Device reassignment:** old machine accounts and certificates persist after user changes.
- **Deleting wrong shared account:** removing a departed person's service account halts systems still serving valid needs.

When resolving, separate **human identity**, **machine identity**, **accountable owner**, and **actual credentials**. Handing over ownership and rotating secrets may be more vital than deleting an active bot immediately. No-longer-valid permissions must be revoked per review; any retained permission for service continuity needs a valid owner and re-check deadline.

## 14. Monitoring, Alerting, and Auditing

A useful dashboard distinguishes **API operation success rate** from **actual post-reconciliation permission accuracy**.

| Metric | Definition | Use |
|---|---|---|
| **Provisioning failure rate** | Failed ops by connector, action type, reason | Pinpoint system or mapping failures |
| **Partial completion rate** | Workflows with both succeeded and failed steps | Identify cross-system divergence |
| **Time to provision** | From valid request to verified state | Evaluate Joiner readiness |
| **Time to revoke** | From required revocation milestone to verified deprovision | Measure Mover/Leaver risk |
| **Unknown outcome backlog** | Count of timed-out/unverified ops | Prevent duplicates and lingering wrong access |
| **Retry exhaustion count** | Jobs exceeding retry caps or in DLQ | Prioritize root causes |
| **Reconciliation mismatch count** | Unclosed desired–observed discrepancies | Measure missing and excess access |
| **Orphan account count** | Accounts unlinked to valid owner/relationship | Find orphaned accounts |
| **Residual access after Leaver** | Rights/accounts still active past cutoff | Prioritize security alerts |
| **Stale event rejection** | Jobs rejected due to old version | Measure lag and guard against reordering |

### What Should Be Logged?

- **Source:** eventId, source, subjectId, relationshipId, source version.
- **Decision:** policy version, event type, desired state, related approvals/exceptions.
- **Orchestration:** workflow ID, operation ID, connector ID, correlation ID, timestamps, processing order.
- **Execution:** request kind, target object ID, sanitized error code, retry count, response type.
- **Reconciliation:** observed state, diff, readback time, final outcome.
- **Remediation:** owner, ticket, deadline, compensating controls, approver, and closure evidence.

**Never log access tokens, refresh tokens, API keys, passwords, private keys, MFA codes, or unnecessary sensitive identifiers.** Error outputs in some APIs can contain full personal payloads or credentials; sanitize before shipping to SIEM and observability platforms.

### Risk-Based Alerting

- **Critical:** Leaver retains critical access paths, privileges mistakenly granted, broad deprovisioning connector outage.
- **High:** Mover retains sensitive old rights, bulk provisioning failures, orphan accounts in critical systems.
- **Operational:** Joiner lacks low-sensitivity access, notification delivery failures, routine updates retrying.

Alert thresholds and SLAs are set by the organization per sensitivity and business impact rather than applying one value to all services.

## 15. End-to-End Scenario: Account Created Yet Missing Permissions

Suppose **Lan**, internal identity ID **person-2046**, joins Finance on **01/12/2026**.

**Step 1 — HRIS emits Joiner.** IAM receives the valid event, verifies identity proofing per policy, and computes baseline access: IdP account, read access to financial reports, and the Finance app group.

**Step 2 — IdP succeeds.** Account created in appropriate state, MFA enrollment notice issued. IdP returns accurate outcome for its managed scope.

**Step 3 — SCIM User succeeds yet Group fails.** Target app creates User, then the connector calls the group update API and receives **429 Too Many Requests**. Workflow enters **PARTIALLY_COMPLETED**; IAM persists target user ID, group operation ID, reason, and retry schedule.

**Step 4 — Controlled retry.** Connector waits per rate-limit/backoff guidance, checks current permission state, and executes the group addition idempotently. If the group was already assigned by an earlier retry whose response was lost, the state check avoids duplicate actions.

**Step 5 — Reconciliation.** After the API succeeds, IAM reads back groups/entitlements. If Lan actually holds report-read access matching desired state, this item shifts to **VERIFIED**. If access still lags, IAM retains pending/failed status and follows the connector contract without claiming the user is fully ready.

**Step 6 — Mover three months later.** Lan shifts to payment accounting. IAM removes invalid old Finance groups, computes new rights, and checks SoD. If the connector fails to remove old groups, this is an **excess access** failure prioritized over merely tracking missing new access.

**Step 7 — Leaver six months later.** HRIS sends an effective Leaver. IAM blocks IdP, revokes sessions and permissions per target. If the Finance app cannot deprovision immediately, the process stays **OPEN/PARTIAL**, with a ticket, owner, and mitigations. Only upon verifying actual state is completion recorded.

This example illustrates three rules: **local success is not full-workflow success; retries must be safe; and post-Leaver revocation failure is riskier than delayed new grants**.

## 16. Checklist to Prevent Provisioning Failures

1. **Authoritative sources:** does the system have authoritative sources per identity type, stable subject IDs, and clear employment relationships?
2. **Target identifiers:** are mappings from root identity to target account ID persisted and checked before creating or revoking?
3. **Policies:** are RBAC/ABAC, SoD, approvals, licenses, and temporary access verified before provisioning?
4. **Connectors:** have schemas, SCIM/API capabilities, connector permissions, rate limits, and target handling of `active`/groups been tested?
5. **Idempotency:** do events/workflows and individual grant ops guard against replays, post-write timeouts, and duplicate accounts?
6. **Versioning:** are stale jobs blocked from overwriting current state or reopening revoked access?
7. **Transient errors:** are retries bounded with backoff/jitter, handling 429/5xx, DLQs, and assigned handlers?
8. **Permanent errors:** are validation, conflict, and policy denials classified and fixed at the authoritative source?
9. **Partial success:** do workflows maintain separate states per system, account, and entitlement?
10. **Reconciliation:** post-operation, is actual state read back and compared against desired–observed?
11. **JML:** are Joiner missing rights handled; do Movers revoke old rights; do Leavers prioritize blocking all scoped access paths?
12. **Non-human:** are service accounts, bots, device credentials, and owners managed/revoked under valid lifecycles?
13. **Security:** are tokens, secrets, documents, and PII stripped from logs and notification systems?
14. **Auditability:** can you trace who requested, who approved, where it failed, how it retried, and when outcome was verified?
15. **Escalation:** do residual access exceptions have clear owners, deadlines, compensating controls, and accountability?

### Takeaway

**Provisioning failure is the divergence between accounts/permissions required by current state and policy versus what target systems actually provide.** Root causes must be classified, retries executed safely, duplicates and stale events prevented, partial failures tracked, and **actual state reconciled**. Within the IAM lifecycle, **Joiners** need accurate rights, **Movers** must revoke invalid old rights, and **Leavers** must block expired access paths. HTTP results or success alerts are only partial evidence; **technical completion must be verified at the target system**.
