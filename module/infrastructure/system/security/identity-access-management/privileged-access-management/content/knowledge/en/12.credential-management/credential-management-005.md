# Credential Release After Approval

Credential release after approval is the PAM step that allows a user, workload, or intermediary component to use a credential after the request has been approved and all current issuance conditions are satisfied. The credential may be an administrative password, SSH key, API credential, or short-lived privilege generated per policy.

Approval is a decision for a specific scope. It should not become unrestricted vault read access. Between the time of approval and the time of issuance, the requester's account, target status, target permissions, or risk level can change. Therefore, PAM must re-verify before retrieving and using the secret.

Within the Credential management chapter, this lesson focuses on the boundary between a valid approval and the actual release action. The objective is to maintain least privilege, time limits, consumer identity attribution, and sufficient evidence for audits or incident response.

## 1. Objectives and Terminology

After this lesson, learners can:

- Distinguish requests, approvals, release decisions, and credentials that have been disclosed or used.
- Identify attributes that must be bound within an approval.
- Design release-time checks and privilege limits for the issuing service.
- Distinguish secret disclosure, workload issuance, and credential usage via a gateway or broker.
- Handle retries, replays, concurrent issuance, and delivery errors without assuming exposed information can be recalled.
- Construct evidence chains linking the requester to actual access and revocation.

| Concept | Meaning in this lesson |
| --- | --- |
| Access request | Proposal to use a privilege, identity, or credential on a specific resource |
| Approval | Decision accepting a described scope and set of conditions |
| Release authorization | Current decision that a specific issuance instance is permitted to execute |
| Credential release | Act of issuing a secret or allowing an authorized component to use it |
| Checkout or lease | Record tracking usage rights, duration, and conditions by design |
| Secret disclosure | The secret value has been moved outside the initial confidentiality boundary |
| Credential use | The credential is used to authenticate or perform actions on the target system |

Terminology may vary across products. What must be preserved is the distinction between approval, issuance, usage, and termination of access. A successful approval does not prove the credential was fetched; fetching a credential once also does not prove the user performed only one action.

## 2. What Must an Approval Authorize?

### 2.1. Binding to an Unambiguous Scope

| Attribute | Illustrative example | Reason for binding |
| --- | --- | --- |
| Requesting user or workload | Stable subject ID, identity source | Prevent transferring approval to someone else |
| Resource | Target ID, environment, tenant, and sub-scope if any | Prevent using a development approval for production |
| Effective identity | Administrative account or permitted role | Prevent switching to a higher-privilege account |
| Purpose and task | Maintenance of Orders service | Help approvers evaluate need and boundaries |
| Delivery method | Open session via gateway or issue token to workload | Displaying passwords carries different risk than mediated usage |
| Time | Release window, privilege end timestamp | Prevent reusing old approvals outside the approved window |
| Usage count or mode | One session open, one checkout, or multi-use policy | Prevent turning a one-time approval into unlimited issuance |
| Conditions | Step-up authentication, device, network source, session controls | Tie the decision to necessary context |
| Policy | Policy ID and version or decision trace | Explain basis for approval and handle policy changes |

An approval should reference a fixed or version-controlled scope description. If the requester can change the target, account, or release method after approval while keeping the old approval, the decision can be misused.

Do not record secret values in approvals or tickets. Approvers need to know which object the credential belongs to and what permissions it holds; they do not need to view the password to decide on operational need.

### 2.2. Bind to a Logical Object or a Credential Version?

Clearly define whether an approval applies to a logical account or role, or to a specific credential version. Both approaches serve different purposes.

If an approval authorizes opening a session using a maintenance account whose password rotates periodically without changing permissions, the current version may be used per designed policy. If an approval requires a specific version for a specialized business flow, changing versions may demand re-evaluation.

Do not assume every rotation invalidates approvals, nor assume changing credentials never affects approvals. When identity, privilege scope, target, or disclosure level changes, re-evaluate per policy and obtain a new approval if the scope has changed.

With dynamic credentials, the secret may only be generated after approval. In that case, the approval binds the role template, resource, duration, and issuance conditions; the generated output must be verified against those constraints.

### 2.3. Approvers Must Hold Proper Authority

Approval authority should be based on resource, environment, and risk level. If separation of duties is required, verify the requester cannot self-approve, including through another account or an improper delegation flow.

Delegation, multi-level approvals, and quorums require explicit rules: who can substitute for whom, for what duration, how many votes one person counts as, and which changes require re-approval.

Changes to an approver's authority after a decision is made require predefined handling. An organization may mandate re-evaluating unused approvals in certain situations; behavior should not depend on operator guesswork.

## 3. Selecting the Release Method Based on Need

| Method | Usage flow | Points to control |
| --- | --- | --- |
| Use via session gateway | Gateway retrieves or uses credential to open session | User still has action permissions on target; restrict session, target rights, and audit |
| Broker or proxy for APIs | Intermediary holds credential and makes or allows a scoped range of API calls | Limit targets, actions, audience, or scope; prevent arbitrary secret use |
| Credential or token for workload | Authenticated workload receives needed material | Policy per workload identity, delivery channel, caching, lifetime, and revocation |
| Display or allow secret download | Authorized person receives secret value | Once disclosed, deletion of all copies cannot be guaranteed; requires conditions and post-use handling |

Prefer a method that meets the need with an appropriate disclosure level and permissions. Do not describe a gateway as eliminating all risk: users can still run high-impact tasks if target permissions are too broad.

An approval permitting only session opening does not by default permit clicking to view the password. Permission to read secret values and permission to use credentials via an intermediary must be separated if the architecture supports it.

For workloads, approvers may authorize a policy or a specific run depending on organizational model. Each release still must authenticate the real workload; a client-declared application name does not suffice to prove identity.

## 4. Separating the Approval Lifecycle from the Release Lifecycle

```mermaid
flowchart TD
    REQUEST[Request with defined scope] --> REVIEW[Evaluate and approve]
    REVIEW -->|Deny| DENIED[Release not permitted]
    REVIEW -->|Approve| APPROVED[Conditional approval]
    APPROVED --> CHECK[Check at release time]
    CHECK -->|Expired, revoked, or mismatched| BLOCK[Block release and log reason]
    CHECK -->|Eligible| RESERVE[Reserve usage slot per policy]
    RESERVE --> FETCH[Fetch or generate properly scoped credential]
    FETCH --> DELIVER[Deliver or use via intermediary]
    DELIVER --> TRACK[Track usage and termination]
    TRACK --> CLOSE[Revoke, rotate, or close per policy]
```

An approval may still be valid while a specific release attempt fails. Conversely, an approval may be revoked after a credential has already been disclosed; in that case, surviving access must be addressed rather than merely changing the approval status.

Do not use a single `approved=true` flag as the sole condition for a secret-retrieval API. Require a decision identifier, approved scope, time limits, usage status, and current checks.

A model might track release states such as `requested`, `authorized`, `reserved`, `release_attempted`, `released`, `delivery_uncertain`, `denied`, `failed`, and `closed`. These are illustrative names; what matters is not lumping failures known to be non-disclosing together with cases where disclosure may have occurred.

## 5. Re-checking Immediately Before Release

### 5.1. Current Identity and Context

Authenticate the principal submitting the release request. Do not trust only a request ID or link from an approval email. Verify the principal matches the approved user or workload and remains eligible to use this flow.

If policy requires step-up authentication or device context, verify freshness and compliance at release time. An old authentication event does not by default satisfy all sensitive requests.

For gateways or workloads receiving credentials on a user's behalf, verify both the receiving component's identity and the initiator's context where applicable. Do not let the caller arbitrarily change the secret delivery destination.

### 5.2. Approval and Target Object

Check that the approval exists, is not revoked, is within the usage window, and matches the scope. Cross-check target, environment, account or role, release method, and count limits.

Verify the target has not been offboarded or quarantined; the secret matches the object; and account and credential states do not fall under policy-blocked cases. Use stable identifiers rather than comparing display names alone.

Evaluate current permissions and meaningful post-approval changes. If a new policy tightens permissions or an incident quarantines the target, an old approval must not become a bypass around current controls. Handling policy changes must be clearly designed.

### 5.3. Time and Effective Lifetimes

Separate at least three milestones:

- Deadline to use the approval to initiate release.
- End time of the approved privilege or session.
- Actual lifetime of the credential, token, or grant on the target system.

For example, an approval permits starting release between 02:00 and 02:10 UTC, while access must end before 02:30 UTC. A release at 02:05 does not automatically grant an extra 30 minutes until 02:35.

If the requested duration exceeds the remaining window, the system may reject or cap the duration per published policy. For short-lived tokens or grants, do not issue validity exceeding applicable limits and provider capabilities.

For static passwords, setting `checkout_until` in PAM does not expire the password at the target. Dedicated enforcement mechanisms such as session limits, credential replacement, or target privilege management are needed.

### 5.4. Check Pseudocode

The following example illustrates constraints, not a product API:

```text
subject = authenticate_current_caller(request)
approved_scope = load_approval(request.approval_id)
verify_subject_and_scope(subject, request, approved_scope)
verify_approval_state_and_time(approved_scope, trusted_now)
decision = evaluate_current_release_policy(subject, approved_scope, context)
deny_unless_permitted(decision)
reservation = reserve_allowed_use_atomically(approved_scope, request.idempotency_key)
credential_handle = obtain_credential_for_bound_target(reservation)
perform_bound_release(credential_handle, reservation)
record_release_outcome_without_secret(reservation, outcome)
```

Verification and reservation must be designed so concurrent requests cannot both consume a one-time grant. Credential retrieval must not accept an arbitrary secret path or target outside the verified scope.

This is a logical description and does not resolve every detail such as distributed transactions, process crashes, reservation timeouts, or audit durability. During implementation, define behavior for each failure point.

## 6. Anti-Replay and Handling Concurrent Issuance

### 6.1. One-Time Use Must Have Enforced State

An approval limited to one use cannot rely solely on the UI hiding a button after clicking. Two requests can arrive from two tabs, two gateways, or a retrying client nearly simultaneously.

An atomic update or equivalent coordination mechanism is required for usage limits. Reservation state must bind to the specific approval, principal, object, release method, and operation instance.

Count limits must have clear semantics. One session open may involve multiple protocol steps; one checkout does not necessarily equal one authentication event at the target. Do not use a one-time approval to promise that a static password can only be used once after being displayed.

If multiple uses are allowed, define the count, window, concurrency limit, and scope of each use. Do not let retries become a way to open unlimited additional sessions.

### 6.2. Scoped Idempotency

Idempotency keys help recognize resends of the same operation when supported by design. They must be bound to identity, approval, and critical parameters.

If an old key is reused with a different target, recipient, or method, the system must detect a conflict. Do not treat a client-chosen key as proof that the caller is authorized to receive an earlier result.

Returning the status of an existing operation can be safer than executing release again. If re-retrieving a secret-containing result is permitted, define explicit policy for authentication, duration, storage, and disclosure count; do not assume replaying a secret response is harmless.

Do not cache plaintext responses indefinitely just to make retries easier. In mediated flows, bound operation or session identifiers can be used instead of re-issuing secrets.

### 6.3. No Certain Delivery from a Timeout Error

Consider this sequence: PAM retrieves a password, sends the response, and loses the connection before the client confirms. At least two possibilities exist: the client never received it, or the client received it but confirmation was lost.

Therefore, do not classify this case as "unreleased" and automatically refund the usage slot. Retain a status such as `delivery_uncertain`, treat the credential as potentially disclosed, and handle according to risk level.

If the error certainly occurred before the credential could be issued or used, the reservation may be canceled per policy. Criteria must be based on observed failure points, not solely on the client reporting failure.

For session-opening commands, the target may have accepted authentication even if the gateway missed the response. Reconcile the session or operation before opening another, avoiding unintended duplicate sessions.

## 7. Designing Release Service Boundaries

### 7.1. The Approval Service Does Not Need to Read All Secrets

The approval component needs scope and context to decide. The release component needs permission to use the exact credential per the current decision. Holding an approval should not translate into arbitrary query rights against the secret store.

If an authorization artifact or reference is passed between services, the receiving component must verify authenticity, intended audience, lifetime, scope, and usage status per the trust model.

A valid signature does not itself prevent replay or prove a decision remains valid after revocation. Verification mechanisms suited to the system's lifetimes and revocation requirements are necessary.

If an artifact acts as a bearer capability, obtaining it can grant access within its scope. Do not place such artifacts in URLs, logs, or unprotected messages.

### 7.2. Blocking Use of Service Privileges to Switch Objects

The release service may hold stronger vault privileges than end users. It must use the object bound by the decision, not an arbitrary secret path from the caller.

For example, a request approved for `asset:orders-prod-02` with a maintenance account must not allow swapping a parameter to retrieve a domain admin credential. UI-only validation is insufficient; the executing backend must preserve the binding.

The recipient must also be fixed or derived from trusted configuration: an assigned gateway, authenticated workload, or permitted user channel. Do not send secrets to a callback URL modified by the requester after approval.

### 7.3. Protecting Channels and Auxiliary Data

Deliver over a protected channel and verify the proper recipient per architecture. Restrict secret storage in browser caches, logs, tracing, error messages, temporary files, and support tools.

If secret display is permitted, the UI must make clear the action discloses a secret. Copy restrictions or display timers are only supporting measures; they do not prove the user did not memorize, photograph, or save it elsewhere.

For workloads, avoid passing secrets in command-line arguments or URLs where they can leak via history, process inspection, or access logs. Concrete distribution methods must suit the environment and not expand read permissions beyond authorized consumers.

## 8. Auditing from Approval to End of Usage

| Milestone | Content that should exist |
| --- | --- |
| Request creation | Request ID, principal, purpose, target, effective identity, method, and proposed duration |
| Approval | Approval ID, authorized approver, approved scope, conditions, and timestamp |
| Release evaluation | Current identity, policy or decision reference, outcome, and reason code |
| Usage reservation | Release ID, related approval, limits, and reservation status |
| Credential retrieval or generation | Object and version references where appropriate, executing component, outcome |
| Delivery or session opening | Bound recipient, method, session or operation ID, observed outcome |
| Delivery error | Failure point, potential disclosure, uncertain state, and next action |
| Termination | Check-in, session closure, privilege revocation, rotation, or errors needing handling |

Do not log passwords, tokens, private keys, or response bodies containing secrets into audits. Secret version references are not secret values and still require appropriate access control.

Distinguish `release_intent_recorded`, `credential_obtained`, `delivery_attempted`, and final outcomes per observability. An HTTP success response does not prove the user did not copy the secret; a timeout also does not prove the secret failed to arrive.

If durable evidence is required prior to release, the design needs an appropriate write-confirmation point. Recording intent beforehand and outcome afterward aids investigation, without forming an atomic transaction spanning vault, network, and target system.

When execution halts mid-step, incomplete states must be reconciled. Do not fabricate success events merely to make the audit trail look complete.

Link the original identity to the effective target identity. A gateway may use a shared account while the requester is a personal account; logging only the shared account loses individual accountability.

## 9. Ending Access and Handling Credentials After Release

### 9.1. Check-in Is a Management Signal

A user clicking check-in may indicate they finished work. It does not prove all secret copies were deleted, sessions closed, or tokens expired.

For disclosed static credentials, policy may require post-use rotation. Changes must account for dependencies and other checkouts; do not change the password of a shared service account without coordinating consumers.

If exclusive checkout is required, there must be enforcement and exception handling. A checkbox in a request does not stop two people from knowing the same password via another channel.

### 9.2. Short-Lived Credentials and JIT Privileges

Short-lived credentials or grants can limit validity if the target system enforces lifetimes properly. Track creation, expiration, and revocation outcomes; do not treat PAM metadata expiration as sufficient.

Revoking an approval after release must trigger appropriate actions if policy requires: blocking new releases, terminating sessions where supported, revoking target privileges, or rotating disclosed credentials.

Changing a password or client secret does not necessarily close authenticated sessions or invalidate all issued access tokens. Handle those objects via the target system's and provider's mechanisms.

### 9.3. JEA Task Restrictions

An approval permitting only a subset of tasks must connect to enforcement mechanisms at the gateway, endpoint, or relevant environment. Writing "restart service only" in the justification does not block a full-privilege shell.

If the platform cannot restrict tasks as required, adjust the privilege model or re-evaluate scope prior to release. Session recordings support monitoring and investigation; they do not replace action-blocking mechanisms.

## 10. Failures and Emergency Paths

| Scenario | Behavior to define |
| --- | --- |
| Approval service unresponsive | Do not automatically turn unverified requests into approved; use designed exception mechanism if needed |
| Policy has changed | Evaluate against current rules and require re-approval when scope no longer fits |
| Vault cannot retrieve credential | Record failure or uncertainty at exact failure point; do not send unverified old secrets as substitutes |
| Credential mismatches target | Reconcile or recover per procedure; do not retry infinitely |
| Audit lacks mandatory durability | Apply approved operating mode; do not silently drop evidence requirements |
| Recipient disconnects | Retain potentially disclosed state and handle controlled retries |
| Expires while waiting for issuance | Re-verify before next action; do not extend rights merely because the queue was slow |

Using cached decisions or unexpired artifacts during central service outages is appropriate only with a designed trust model and revocation rules. Do not treat caching as a default excuse to skip checks.

Break-glass is a separate emergency workflow with an accountable owner, scope, duration, alerting, and post-use reconciliation. It should not be a hidden branch automatically permitting release whenever normal workflows fail.

During suspected credential compromise incidents, preserve evidence and coordinate with owners. Revoking or changing the credential at the target and handling issued tokens and sessions may be required, not just canceling an approval in PAM.

## 11. Scenario: Release for Production Maintenance

An needs to maintain an Orders server between 02:00–02:30 UTC. The request permits only opening one session via a gateway using a maintenance role, with step-up authentication and task restrictions per configured enforcement capabilities.

### Step 1: Scoped Approval

An authorized approver approves `req-205` into `approval-571`. The scope is fixed: An, Orders production target, maintenance role, gateway method, one session open, and access ending before 02:30.

The approval permits initiating release until 02:10. It does not permit An to view the password or switch to another target.

### Step 2: Pre-Release Verification

At 02:05, An authenticates and requests opening a session. PAM checks identity, step-up authentication, approval state, current policy, and target. Requested duration is capped so it does not exceed 02:30.

The password may have rotated after approval time. If the approved scope was the logical account with unchanged privileges, the system fetches the current version per policy. If the account now holds privileges outside the approved scope, halt for re-evaluation.

### Step 3: Reservation and Session Opening

Two tabs submit requests simultaneously. The reservation mechanism allows only one new usage; the other request receives the existing operation status or is denied per rules.

The gateway is bound to the exact target, retrieves the credential, and opens the session. Audit links An, approval, release ID, effective account, and session ID.

### Step 4: Uncertain Delivery

Suppose the gateway sent authentication to the target, but the control connection dropped. PAM does not assume no session exists and grant another open. It keeps an uncertain state and reconciles with the gateway or target.

If a session already exists, the workflow handles that session per policy. If a new release is needed, an appropriate decision is required rather than erasing traces of the prior attempt.

### Step 5: Termination and Verification

The session ends, and temporary privileges are revoked or expire per target mechanism. If revocation errors remain, the record is not described as safely completed merely because An closed the window.

If an exception allowed displaying the password, ending the display window still does not revoke copies. Post-disclosure policy specific to that method must be applied.

## 12. Acceptance Testing Matrix

The following cases serve design and testing in approved environments. Production credentials are not required to test logical behavior.

| Case | Required outcome |
| --- | --- |
| Right person, valid approval, matching target and method | Scoped release with evidence |
| Someone else uses An's approval | Denied even if knowing approval ID |
| Changing target, account, or secret path | Denied or requires new evaluation |
| Session-open approval used to view password | Blocked unless that disclosure method is authorized |
| Approval expired, revoked, or before window | No new release outside conditions |
| Principal disabled after approval | Handled per current policy, not merely trusting old approved state |
| Two concurrent requests using one-time approval | Does not create two new releases violating limits |
| Retry with same idempotency key and context | Receives status or result per policy; no unintended new operation |
| Old idempotency key with different parameters | Conflict detected and misuse blocked |
| Timeout after potential disclosure | Uncertain state kept; usage slot not automatically refunded |
| Wait time exceeds access deadline | Denied or duration capped per rules |
| Meaningful policy or target privilege change | Re-evaluated and re-approved as needed |
| Approval revoked after release | New releases blocked; surviving access handled per design |
| Logs or traces on error branches | Contain no secrets, sensitive tokens, or info sufficient for unauthorized release |
| Check-in or session termination | Distinguishes termination signal from actual revocation outcome |

Record results using operation identifiers, conditions, observed outcomes, and audit references. Do not store credential values in test reports.

## 13. Operational Metrics and Common Design Flaws

Useful metrics include time from approval to release, post-approval release rejection rate, unused expired approvals, uncertain delivery operations, blocked replay count, and incomplete revocation or rotation work.

Long wait times may reflect an awkward workflow, yet should not be fixed by making approval windows indefinite. Review processes, maintenance schedules, and entitlement-granting methods within appropriate scope.

| Design flaw | Consequence | Remediation |
| --- | --- | --- |
| Checking only an approved flag | Ignores identity, scope, and current changes | Enforce release decision with full bindings |
| Approval does not fix target or method | Allows object switching or increased disclosure | Bind scope and control versions |
| One-time limit only in UI | Concurrent requests can release multiple times | Enforce limits backend-side with durable state |
| Timeout treated as certainly undisclosed | Retries may leak further or open extra sessions | Track uncertain states and reconcile |
| Check-in treated as password revoked | Already fetched copies remain usable | Enforce target credential handling per policy |
| Approval for narrow task grants full shell | Actual privileges exceed approved scope | Apply appropriate target privilege and task restrictions |
| Release service trusts caller secret path | Service privileges can fetch other secrets | Derive objects from bound decision |
| Only approval auditing exists | Unknown who received or used credentials | Link release, session, usage, and revocation |

## 14. Design Exercise

Design two flows: an administrator opening an SSH session via a gateway, and a workload receiving an API token after a single run is approved.

1. Define approval fields and distinguish logical objects from credential versions.
2. Select release method, recipient identity, and how to prevent switching release targets.
3. List current checks prior to fetching secrets or generating tokens.
4. Design one-time limits, idempotency, and behavior when two requests arrive concurrently.
5. Describe three failures: before fetching credentials, after sending without confirmation, and after the target accepted authentication.
6. Specify what enforces lifetimes in PAM and at the target system.
7. Build a secret-free audit chain, including uncertain states and revocation errors.
8. Write closure criteria after check-in or session termination.

A design meets requirements when every release has an approved scope, a current decision, and evidence of observed outcomes. An approval holds control significance only when connected to how the credential is actually issued, used, and terminated.
