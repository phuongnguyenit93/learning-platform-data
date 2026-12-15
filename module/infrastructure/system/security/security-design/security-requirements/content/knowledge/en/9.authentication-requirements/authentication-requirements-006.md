# Step-up authentication

## 1. What problem does step-up authentication solve?

A valid sign-in session does not mean the user operating that session is permitted to perform every sensitive operation without additional verification. The session may have existed for too long, been created with a method not strong enough for the upcoming action, or be used by someone else after device control was lost.

**Step-up authentication** is the process of requiring a subject to provide authentication evidence satisfying higher or more specific conditions before the system allows an action to proceed. Those conditions may relate to the authentication method, freshness of the authentication, user presence, or binding between the evidence and a specific operation.

For example, a system allows staff to read documents after signing in with a password and a verification code. When a staff member wants to change the payout bank account, the system requires reauthentication using a method approved for that operation and accepts the result only for that exact pending change.

Security requirements should not stop at "critical actions must have MFA." Clearly specify:

- Which operations or conditions trigger the additional requirement?
- Which evidence is accepted, and what makes that evidence sufficient for this purpose?
- How old is the evidence allowed to be?
- Which subject, session, tenant, and operation does the result apply to?
- How many times and for how long can the result be used?
- How does the system handle inability to verify, risk changes, or dependent service failures?
- What data, logs, and test cases prove the requirement was enforced?

In security requirements engineering, step-up is a checkpoint connecting identity-misuse risk to execution decisions. It must have verifiable conditions and must be protected across every execution path for the operation.

## 2. Distinguishing concepts easily confused

| Concept | Core question | Relationship to step-up |
|---|---|---|
| Initial authentication | Who is establishing a session, based on what evidence? | Establishes the initial authentication context for policy comparison |
| Multi-factor authentication, MFA | Which independent factor categories were verified? | Can be a step-up requirement, but does not fully describe freshness or usage scope |
| Reauthentication | Can the subject re-prove identity at this moment? | Can satisfy freshness requirements; re-entering the same password does not upgrade method strength |
| Step-up authentication | What evidence does the current context lack to perform this action? | Supplements or refreshes evidence according to a defined policy |
| Authorization | Does the subject have permission to perform this action on this resource? | Still mandatory, even if step-up succeeds |
| Business approval | Has the action been approved by an accountable person? | A separate condition; may require the approver to step up as well |
| Transaction intent confirmation | What exact content is the user confirming? | Requires separate design if protecting specific amounts, recipients, or data |

Entering two passwords or entering the same password twice does not form two independent factors. Multi-factor authentication performed hours earlier also does not satisfy a requirement for "authentication within the last five minutes."

Similarly, a user may complete step-up yet still lack permission to delete another tenant's data. Stronger authentication does not create extra roles or expand permission scope.

## 3. Starting from assets, risks, and actions to protect

Do not decide step-up solely based on screen names. Enumerate actual operations and consequences if a session is hijacked or authentication evidence is misused.

| Asset or scenario | Threat to address | Protective condition to specify |
|---|---|---|
| Recovery email and MFA methods | Session holder swaps recovery path to seize long-term control | Verify with a trusted method; appropriate change controls and notifications |
| Payout bank account | User is misled or session hijacker changes recipient | Require fresh evidence and bind the result to change content |
| Customer data export | Stolen session is used to download sensitive data in bulk | Check permissions, freshness, and method before generating export or granting download |
| Granting admin roles | Regular session is used to elevate privileges | Step-up for actor, role-granting permission check, and approval workflow if applicable |
| Deleting or restoring critical data | Irreversible actions or actions altering protection state | Appropriate authentication bound to target dataset, version, and operation scope |
| Creating service access keys | Hijacked session is converted into long-lived access | Protect key issuance, key scope, lifetime, and revocation capability |

Signals such as a new device, anomalous behavior, or changed access location can cause policy to demand extra evidence. They do not themselves prove identity and do not replace fixed requirements for sensitive operations.

The specification should define which cases allow step-up and which must deny, lock the flow, or transition to a recovery workflow. A session identified as untrustworthy may need termination rather than merely presenting another challenge.

## 4. Modeling context and decision outcomes

### 4.1. Data policy needs to know

A step-up decision typically depends on:

- **Subject:** stable internal identity ID, account status, and permitted methods.
- **Session:** session ID or session family, creation time, revocation status, and device binding if supported by design.
- **Tenant:** organizational domain and active membership relation.
- **Action:** operation type, target resource, version, and sensitive parameters.
- **Existing evidence:** method, verified assurance properties, and actual authentication timestamp.
- **Risk signals:** source, reliability, update timestamp, and missing-data state.
- **Policy:** rule version, accepted method set, freshness, and result usage scope.

Never take `userId`, roles, assurance levels, or authentication timestamps from browser-declared data and treat them as evidence. Attributes influencing decisions must be generated, verified, or looked up via trusted components.

### 4.2. Three outcomes to distinguish

Policy outcomes can be modeled as follows:

```text
DENY
    Subject lacks permissions, account is locked, session is revoked,
    or state forbids proceeding per policy.

REQUIRE_STEP_UP
    Subject may proceed with the flow but currently lacks evidence
    satisfying required method, freshness, or scope.

ALLOW
    Current permissions and all authentication conditions are satisfied
    for the exact action, resource, and context.
```

Outcome names are design examples, not a mandatory protocol. What matters is not conflating "not yet additionally authenticated" with "unauthorized," and never allowing an additional authentication step to turn `DENY` into `ALLOW`.

If the account already holds evidence fully satisfying policy, the system may skip re-prompting. However, policy may mandate fresh evidence per transaction; in that case, a shared result within a time window is insufficient.

## 5. Specifying method, freshness, and validity scope

### 5.1. Accepted methods

Do not store only a boolean `mfaDone=true`. You need to know which method was verified, relevant assurance properties, and the evidence issuer.

For example, a project might accept password plus authenticator app code for certain profile edits, while requiring a login-spoofing-resistant method with user verification for sensitive admin actions. These two condition sets must be documented separately rather than inferred from the number of screens traversed.

If allowing passkeys or security keys, specify the actual properties to verify, such as matching service context and user verification result. Do not assume all configurations sharing a method name satisfy the same policy.

Requirements must also cover method enrollment. Never allow an attacker holding only a low-assurance session to enroll a new method and immediately use that method to satisfy step-up protecting the account. Enrolling, replacing, and recovering methods need a dedicated trust path.

### 5.2. Authentication freshness

Distinguish at least three timestamps:

| Timestamp | Meaning | Common mistake |
|---|---|---|
| `authenticated_at` | When policy-compliant evidence was verified | Using initial sign-in time for all supplemental methods |
| `issued_at` | When the result or token was issued | Refreshing a token and treating it as just reauthenticated |
| `expires_at` | When the result expires | Accepting an unexpired result even though authentication is too old |

A requirement may stipulate: at action execution time, elapsed time since compliant authentication does not exceed 300 seconds. Then, reissuing a token a minute later must not reset `authenticated_at` without a fresh authentication.

Time comparisons must use server-side time sources. If services have an accepted clock skew, document the limit and calculation so usage windows are not accidentally extended. Implausible future authentication timestamps must be handled per policy rather than defaulted to "very fresh."

### 5.3. Validity scope

There are three common models, and the project must choose explicitly for each action:

1. **Per-session within a short window:** the result is reused for a defined set of actions within the same session.
2. **Per operation group:** the result is valid only for a declared set of permissions or resources.
3. **Per specific operation:** the result binds to one pending request, specific content, and a limited usage count.

Lifetime and scope are two independent conditions. A still-valid result for "view sensitive info" is not automatically valid to "create admin key." Switching tenants must also not carry over the result unless policy explicitly permits it.

## 6. Binding step-up to the operation actually executed

### 6.1. Why authenticating the right person may still be insufficient

Suppose a user initiates changing the payout account from A to B, completes step-up, and the final request contains C. If the system only checks a "stepped up" flag, the authentication may be used to execute a different change than the one protected.

For operations requiring content protection, the server must hold an authoritative description of the pending operation. Post-step-up evidence or execution rights must bind to that description.

Binding fields may include:

```text
subject_id
session_id
tenant_id
operation_id
action
resource_id
resource_version
parameters_digest
policy_version
authenticated_at
expires_at
```

`tenant_id` is a dedicated field, never arbitrarily inferred from caller-supplied resources.

`parameters_digest` represents a checksum of critical parameters computed according to an agreed canonical encoding. A hash value alone does not prove who approved the content. It only helps detect tampering when contained within an integrity-protected record or message.

The step-up result can reside entirely server-side or be represented by a protected message. If using signed messages, a signature does not inherently prevent replay; state tracking or usage counters are still required when policy mandates single-use.

### 6.2. Step-up differs from transaction intent confirmation

A normal authentication challenge may prove the user just used a valid method, yet may not prove they saw and confirmed the exact amount or recipient.

If the threat model includes tampering with transaction contents, the specification must state how critical data is displayed, how it binds to evidence, and which component is trusted to display it. Merely adding an "Are you sure?" screen inside the same compromised browser does not create a trustworthy confirmation channel.

Never claim step-up handles every scenario where the browser or device is already compromised. Define protection limits and add transaction confirmation mechanisms when risk demands it.

### 6.3. Content changes invalidate old results

If the recipient, amount, granted permissions, target resource, or data version changes, the system must re-evaluate against policy. Under a per-operation binding model, changing protected fields invalidates the old result for the new operation.

Never let the browser send an authenticated operation ID alongside an arbitrary parameter set. The server must match against or execute from pending data it manages itself.

## 7. Reference flow and architectural boundaries

```mermaid
sequenceDiagram
    actor U as User
    participant UI as UI
    participant API as Business API
    participant P as Policy & Authorization
    participant A as Auth Service
    participant DB as State Store
    U->>UI: Request sensitive operation
    UI->>API: Send request
    API->>P: Check permissions and auth conditions
    P-->>API: Step-up required per policy
    API->>DB: Store pending operation and protected content
    API-->>UI: Return operation reference and auth requirement
    UI->>A: Initiate challenge for operation
    A->>DB: Verify subject, session, and challenge state
    A-->>UI: Appropriate challenge
    U->>UI: Provide evidence
    UI->>A: Submit challenge response
    A->>A: Verify evidence and freshness
    A->>DB: Close challenge, create scoped result
    A-->>UI: Step-up authentication succeeded
    UI->>API: Request continuation of exact operation
    API->>P: Re-check current permissions and policy
    API->>DB: Verify binding, consume execution right, and write change
    API-->>UI: Execution result
```

The diagram shows the success flow. Every failure point still needs deterministic behavior. The business API decides whether execution is allowed; the UI merely guides the user to satisfy requirements.

Key architectural requirements include:

- Do not protect only the screen while direct APIs, legacy APIs, or admin interfaces perform the operation unchecked.
- Never accept `stepUp=true` flags, assurance levels, or authentication timestamps self-set by the caller.
- Verify validity, trusted source, intended audience, scope, and expiration of the result before use.
- Re-check permissions and account status at execution time, as they may change while the user authenticates.
- Protect against request forgery and protect sessions per application model; step-up screens do not replace those controls.
- Bind results to the appropriate session or execution context, preventing one session's result from unlocking another session.

If using external identity sources, specify which evidence suffices to infer method and freshness. Never assume a successful sign-in redirect always means the external source re-prompted the user. The system must verify results from configured trusted sources and have rules mapping them to internal policy.

## 8. Lifecycle of challenges, results, and operations

### 8.1. Do not mix three state types

| Object | Example lifecycle | What to protect |
|---|---|---|
| Authentication challenge | Created → pending → verified, expired, or cancelled | Exact subject, session, purpose, attempt limit, and anti-reuse |
| Continuation result | Issued → valid → used, expired, or revoked | Scope, binding, usage count, and integrity |
| Business operation | Pending → executed or cancelled | Content, current permissions, consistency, and anti-duplication |

An already-verified challenge should not keep generating multiple independent results. A single-use result must not revert to unused merely because the client missed a response.

### 8.2. Concurrency, replay, and retries

Two requests carrying the same result may reach two servers nearly simultaneously. A "check unused, execute, then mark used" pattern across discrete steps can let both pass.

When data resides in a single transactional store, execution rights can be consumed and business changes written in one atomic transaction with proper state predicates. The goal is ensuring at most one valid state transition produces a business side effect.

If the action spans multiple services or has external effects, specify state coordination, idempotency locks, and partial-failure handling. Never assume every system fits inside a single database transaction.

Retry requirements must distinguish:

- Resubmitting the exact completed operation: return stored status or result per policy without executing again.
- Submitting a different operation using an old result: reject due to scope mismatch or prior consumption.
- Uncertain whether prior execution succeeded: query authoritative state rather than reissuing rights or re-running external effects blindly.

### 8.3. Revocation and state changes

Policy must specify the impact of sign-out, session revocation, account lock, lost authentication method, permission changes, and policy changes on unexpired results.

For actions requiring immediate invalidation when a session is revoked, checking only the signature of an unexpired token may fall short. The executing component needs a way to know revocation state or an alternate design meeting the committed invalidation deadline.

For background jobs, clarify whether permissions and authentication conditions are checked at enqueue time or when effects actually occur. If effects happen hours later, old evidence should not be inadvertently treated as fresh authentication.

## 9. Sample measurable and verifiable requirement set

Example context: a multi-tenant admin portal allowing administrators to change payout bank accounts. The goal is limiting use of hijacked sessions to alter recipients and preventing result reuse across other operations.

Timeframes below are **illustrative decisions for the hypothetical system**, not mandatory defaults for every product. Real projects must choose based on risk, impact, and operational capability.

| ID | Specification requirement | Acceptance evidence |
|---|---|---|
| SU-01 | All paths invoking `CHANGE_PAYOUT_ACCOUNT` must check step-up conditions server-side, including direct APIs and admin flows | UI-bypass tests fail to alter data when evidence is missing |
| SU-02 | The actor must hold permission to change payout accounts in the target tenant at execution time | Revoking permission after challenge creation causes final execution to fail |
| SU-03 | Action policy must list accepted methods and assurance properties; weaker methods must not auto-substitute upon error | Testing each method and fallback yields results matching the policy table |
| SU-04 | Policy-compliant authentication must occur no more than 300 seconds before execution; token refreshes do not alter this timestamp | Evidence at 300 seconds is evaluated against defined boundary; at 301 seconds is rejected |
| SU-05 | Challenges must bind to subject, session, and operation; expire 120 seconds after creation if incomplete | Switching session, subject, or submitting past deadline fails to yield a success result |
| SU-06 | Step-up results are valid only for one `operation_id`, tenant, resource, and stored change payload; expire 60 seconds after issuance while still subject to SU-04 | Changing recipient, tenant, or operation ID causes rejection even before expiry |
| SU-07 | Each result allows only one effective execution; consumption and data mutation must prevent concurrency races | Two concurrent requests do not produce two effective mutations |
| SU-08 | Each challenge allows at most 5 invalid evidence submissions before cancellation; simultaneously apply cumulative per-subject limits so creating new challenges does not reset the entire attempt budget | A 6th failure cannot be checked against that challenge; consecutive challenges remain bound by configured cumulative limits |
| SU-09 | When evidence cannot be verified or mandatory policy cannot be determined, the system executes no change | Simulating dependency failures shows data unchanged and a deterministic error result |
| SU-10 | Before execution, the system must verify the session is unrevoked and the account remains permitted | Revoking the session post-step-up causes final execution to fail |
| SU-11 | Must log request, success, failure, expiration, execution denial, and execution success events with appropriate correlation IDs | Trace an operation from policy decision to final outcome without logging authentication secrets |
| SU-12 | If protected content or data version changes before execution, old results must not apply to the new content | Parallel resource modification requires re-evaluation and re-authentication as needed |

SU-08 must be supplemented by concrete cumulative limit settings before deployment, e.g., at most 10 failures in a 15-minute sliding window per subject. Network or device limits may assist, yet should not be the sole layer since multiple users share networks and attackers rotate addresses.

For methods with dedicated limits or verification schemes, unify attempt budgets across components. A UI-only limit cannot protect a direct verification API.

## 10. Fallbacks, lost methods, and usability

### 10.1. Fallbacks are part of the same security requirement

If an action mandates evidence with specific assurance properties, never silently downgrade to another method merely because the user cannot complete the primary one.

For example, a "cannot use security key" path allowing payout account changes via email alone can defeat the original policy objective. Alternate paths are valid only if evaluated and specified for that exact action or part of a separately controlled recovery workflow.

Consider all alternate paths: other apps, old devices, backup codes, customer support, admin accounts, and emergency mechanisms. Manual operational paths must also have proper permissions, evidence, and logs; support staff should not have an unpolicied bypass button.

### 10.2. Recovery does not mean immediate action permission

Lost-method workflows may involve supplemental verification, independent approval, notifications, and waiting periods if risk demands. Projects must define which actions remain restricted post-recovery and when trusted status is restored.

Recovery results must revoke or re-evaluate sessions, challenges, and execution rights that may no longer be trustworthy. Never automatically treat a method just enrolled during a weaker flow as sufficient to immediately execute every sensitive action.

### 10.3. User experience must support right behavior

The UI should state the protected operation, remaining time when helpful, and valid ways to proceed. When a challenge expires, users need to know whether the pending operation is preserved or must be restarted.

Accessibility requirements and alternate methods should be designed from the start. This avoids operators building ad-hoc bypasses to handle users unable to complete the default interface.

Do not send verification challenges in an infinite loop. Throttle prompts and allow cancellation to limit users being pressured into approving requests they did not initiate.

## 11. Data, logging, and monitoring

### 11.1. Minimal data for decision-making

The system may need to retain pending operation records, subject, scope, authentication time, method, policy version, usage status, and expiration. Specify access rights, retention durations, and cleanup of expired data.

If an operation carries sensitive data, store only what is needed to execute and prove binding. Do not copy entire payloads into logs merely for debugging convenience.

### 11.2. What must audit events answer?

An event may include:

```json
{
  "event_type": "STEP_UP_EXECUTION_DENIED",
  "subject_id": "subject-demo-017",
  "tenant_id": "tenant-demo-a",
  "operation_id": "operation-demo-921",
  "correlation_id": "request-demo-104",
  "action": "CHANGE_PAYOUT_ACCOUNT",
  "policy_version": "payout-policy-v3",
  "reason_code": "EVIDENCE_EXPIRED",
  "occurred_at": "2026-01-15T08:30:00Z"
}
```

This is an example event structure. Illustrative IDs are not real usable tokens. For session linkage, use dedicated audit reference IDs or appropriately derived values instead of logging cookies or bearer tokens.

Never log passwords, one-time codes, secret keys, replayable tokens, or full evidence containing sensitive data. Log read access and modification/deletion controls must also be enforced.

Internal error codes should distinguish wrong method, wrong scope, expired, already used, and dependency failure. User-facing messages should carry appropriate detail without risking information leakage or enumeration abuse.

### 11.3. Operational metrics must not weaken policy

Track trigger rates, completion rates, expirations, denials, failed attempts, and authentication service latency. Distinguish user cancellations from invalid evidence or service errors.

If completion rates are low, diagnose causes in the method, UI, or operations. Never lower assurance requirements to boost success rates without reassessing risk and approving a policy change.

## 12. Linking requirements to architecture and testing

A step-up requirement can be traced along this chain:

```text
Risk
  → Action and asset to protect
  → Method, freshness, and scope conditions
  → Decision component and enforcement component
  → State, evidence, and logs
  → Acceptance test cases
```

For example, the risk "session hijacker changes payout account" leads to SU-01, SU-03, SU-04, and SU-06. The business API must block unauthenticated call paths; the authentication service must produce compliant evidence; the state store must hold bindings; tests must prove a basic session cannot execute the change.

| Test case | Verification action | Expected result |
|---|---|---|
| Happy path | Valid permissions, method, freshness, tenant, and content | Executes exactly once, with linked events |
| Direct API call | Bypass step-up screen | Zero business side effects |
| Spoofed result | Submit `stepUp=true` or client-set fresh timestamp | Not treated as authentication evidence |
| Wrong method | Fresh evidence missing required properties | Prompts for compliant method or denies per policy |
| Stale freshness | Result just reissued but authentication is too old | Does not execute; requires fresh evidence if allowed to continue |
| Wrong subject or session | Use A's result in B's request, or switch sessions | Rejected due to binding mismatch |
| Tenant switch | Use tenant A result on tenant B resource | Rejected; scope not expanded |
| Parameter swap | Change recipient after completing step-up | Old result does not apply to new content |
| Replay and concurrency | Submit same result multiple times and across servers | At most one valid business effect; retries create no extra effect |
| Mid-flow permission change | Revoke permission after challenge creation | Final check denies execution |
| Revoked session | Revoke session after receiving result | Does not execute per SU-10 |
| Dependency failure | Verification or policy service fails to return trusted answer | Step-up not bypassed; data unchanged |
| Recovery and fallback | Attempt lost-method path or manual support | Enforces recovery policy; opens no weaker unspecified path |
| Expiration and time bounds | Test right before, at, and after limit with controlled server time | Matches comparison rules; never relies on browser clock |
| Audit data | Inspect events across entire flow | Decisions and outcomes traceable without authentication secrets |

Across the development lifecycle, review the requirement set when adding APIs, integrating new identity sources, swapping methods, changing recovery rules, or moving operations to async processing. A seemingly UI-only change can expose an unprotected execution path.

## 13. Specification template for an action

Instead of writing "require strong authentication," use the following template:

> Before executing action **[action]** on **[resource]** within **[tenant scope]**, the system must verify the subject's current permissions and authentication evidence satisfying **[method and assurance properties]**. That authentication must fall within **[freshness window]** at **[checkpoint]**. The result is valid only for **[bound subject, session, operation, and content]**, has lifetime **[TTL]**, and may be used **[usage count / reuse scope]**. When evidence is missing, wrong, expired, revoked, or unverifiable, the system must **[no-effect behavior and how to proceed]**. Execution must emit **[audit event]** and be proved by **[test cases]**.

A complete specification must also define fallback paths, effects of permission and session changes, attempt limits, duplicate-execution prevention, and data protection requirements. Only when these conditions have concrete values linked to risks, architecture, and tests does step-up become an implementable and verifiable security requirement.
