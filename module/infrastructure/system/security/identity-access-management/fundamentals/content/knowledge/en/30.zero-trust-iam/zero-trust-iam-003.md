# Continuous verification

## 1. Why is one login not enough?

A user authenticating successfully at 08:00 does not mean every request from that user remains valid throughout the workday. After login, the account may be disabled, roles may be revoked, the device may fall out of policy compliance, or the resource may move to a higher sensitivity level.

**Continuous verification** is the practice of maintaining access decisions based on evidence and policies that remain appropriate at the time of use. The system checks permissions at necessary access points and re-evaluates upon relevant changes, rather than treating the initial login result as indefinite trust.

In Zero Trust-oriented IAM, the goal is not to force users to enter a password or complete MFA on every button click. The goal is to stop continuing access simply because a principal was accepted earlier.

For example, Lan logs in from a company device to use a document management application. At 09:00, the system receives a trusted event indicating Lan's account has been locked. If the application keeps accepting every request until the token expires in the afternoon, the account lock has not been effectively enforced at that application.

A continuous verification design must answer: which changes render an old access decision invalid, where are those changes propagated, and which component actually blocks subsequent access?

## 2. What gets re-verified?

Access decisions need to bind to a specific principal, resource, action, and context. Relevant evidence can come from multiple layers.

| Information layer | Typical question | Example changes to consider |
|---|---|---|
| Identity | Does the principal still exist and remain allowed to operate? | Account locked or terminated |
| Authentication | Is authentication evidence valid and fresh enough for the operation? | Session too old without re-authentication for a sensitive operation |
| Authorization | Does the principal still hold permission for this resource and action? | Role, membership, or sharing grant revoked |
| Device or workload | Does the executing source meet current policy? | Device flagged with an incident; workload no longer has an approved configuration |
| Session and credential | Has the session or credential been revoked, expired, or mis-scoped? | Access token used for wrong target service; session terminated |
| Resource and environment | Have access conditions for the resource changed? | Document classified as more sensitive or new policy takes effect |

Not every application has all signals available. The design must identify which evidence is mandatory for each action and how to handle missing evidence.

An internal IP address, managed device, or successful MFA prompt can be inputs to a decision. None of those factors automatically grants read permission to all resources.

If Lan lacks `document.export` permission, successful re-authentication must not turn Lan into a user with export permission. Additional authentication satisfies a security condition; it does not replace a business authorization decision.

## 3. Evaluation and enforcement loop

A continuous verification loop typically consists of evidence collection, policy evaluation, outcome enforcement, and change ingestion.

```text
Access request + verified evidence
                    ↓
          Evaluate current policy
                    ↓
     Allow / restrict / request additional evidence / deny
                    ↓
         Enforcement point applies decision
                    ↓
      Observe state and relevant events
                    ↓
        Re-evaluate at appropriate points
```

The following responsibilities can be distinguished:

- **Signal sources** supply identity, permission, device, session, or resource state.
- **Policy evaluation component** combines evidence with rules to produce a decision.
- **Policy enforcement point** protects APIs, services, or resources and applies that decision.

This is a separation of responsibilities for architectural understanding; it does not require every system to deploy these as independent services. An application may combine responsibilities in the same process, yet it still needs to know where decisions are made and where actions are prevented.

An alert written to a dashboard is not enforcement. If the API keeps returning data as before, the system has only observed the change without changing access rights.

### Three triggers for re-evaluation

| Trigger | When does it occur? | Role |
|---|---|---|
| Per request or operation | When reading a resource, calling an API, or performing a sensitive action | Checks the decision at the point of use |
| Event-driven | When an account is locked, permission revoked, device incident detected, or policy updated | Shortens the window an old decision remains usable |
| Time-based | When cached evidence, caches, or stored decisions reach freshness limits | Avoids relying on stale data indefinitely |

These three approaches complement each other. Relying solely on periodic checks can leave a gap between checks. Relying solely on events can miss changes when events are lost or a component does not yet support consuming them.

"Continuous" does not mean all signals are fetched again from their origin for every network packet. It means decisions have checkpoints, validity bounds, and response mechanisms suited to the sensitivity of the access.

## 4. Signal quality determines verification quality

A signal is only useful when the system understands its origin, freshness, and the entity it describes.

### 4.1. Provenance and proper entity binding

Suppose a client sends the header `Device-Compliant: true`. If the application trusts this value directly, callers can self-assert that their devices are secure. Device evidence must come from a source trusted by the system and be bound to the exact device, identity, or session under evaluation.

Similarly, a "session revoked" event must pinpoint the exact session or account scope. Do not terminate someone else's session merely because systems share the same local identifier string without reconciling the issuer or tenant.

For events from an external component, the system must verify sender authenticity, applicability scope, and event identification. Accepting a message containing `accountDisabled=true` from any sender could create a denial-of-service vector.

### 4.2. Evidence freshness

Distinguish between when state was observed at the source and when the application received the notification. A newly received message may contain information that is hours old.

Illustrative evidence example:

```yaml
signal:
  type: DEVICE_POSTURE
  source: managed-device-service
  deviceId: device-27
  subjectId: user-lan
  state: COMPLIANT
  observedAt: "2026-06-01T08:00:00Z"
  receivedAt: "2026-06-01T08:00:05Z"
  sourceVersion: 42
```

This is an illustrative schema, not a mandatory protocol format. Policy must specify how long a `COMPLIANT` state is accepted for the action in question. A suitable window for reading an internal notice may differ from changing administrative permissions.

A source version or sequence number, when available and used properly, can help handle duplicate or out-of-order events. Do not let an old healthy-state event overwrite a newer revocation state just because the old event arrived later.

### 4.3. Unknown does not mean safe

Receiving no information about a device does not mean the device complies with policy. Keep states separate, such as `COMPLIANT`, `NON_COMPLIANT`, `UNKNOWN`, or stale evidence.

| Signal state | Interpretation |
|---|---|
| Fresh enough and confirms condition met | Can be used to satisfy a policy requirement |
| Fresh enough and confirms mandatory condition violated | Disallows actions requiring that condition |
| No data or data too stale | Insufficient evidence; apply rules for missing signals |
| Unverifiable source or entity binding | Do not use as trustworthy evidence |

Do not collapse everything into a single score and allow an "internal network" signal to offset an "account locked" state. Mandatory deny conditions must remain in effect even when other signals look favorable.

## 5. Evaluation outcomes go beyond allow or block

Depending on policy, the system can produce several outcomes:

- **Allow:** current evidence and permissions meet requirements.
- **Restricted allow:** read-only, resource-limited, or short-lived permission under a clearly defined policy.
- **Require additional authentication:** need further proof of account control or authentication freshness.
- **Require remediation:** device or workload must satisfy a condition again before proceeding.
- **Deny or revoke:** disallow new requests, terminate the session, or cut open access channels when supported.

Conditional outcomes must be enforced at the server. For example, if the decision only permits reading, the update API must deny requests even if the UI still shows a save button.

When additional authentication is required, the sensitive action is not executed until the supplementary evidence is verified. Afterward, the system must re-evaluate remaining conditions, because permissions or resource states may have changed while the user completed authentication.

A decision also needs a clear scope and expiration. A decision allowing Lan to read document A in tenant An Phu must not be reused for Lan to export all documents of tenant Binh Minh.

## 6. Illustrative policy for an export operation

Suppose an application has two actions: reading documents and exporting sensitive data. The illustrative policy below is set for this example, not as a standard rule set for every organization.

```text
For all actions:
  - Identity, membership, and session must still be valid.
  - Tenant and resource must match scope.
  - Principal must hold the corresponding business permission.
  - Revoked account or session → deny.

For exporting sensitive data:
  - Requires a policy-compliant device and sufficiently fresh evidence.
  - Requires sufficiently strong and fresh authentication evidence per policy.
  - Missing mandatory device evidence → do not execute export.
  - Lacking authentication freshness while other conditions are valid
    → require additional authentication, then re-evaluate.
```

Several decisions may arise:

| Context | Outcome per illustrative policy |
|---|---|
| Has export permission, compliant device, fresh authentication | May allow export |
| Has export permission, but authentication not fresh enough | Require additional authentication; do not run export yet |
| Lacks export permission even after just completing MFA | Deny export |
| Account locked | Deny; do not use MFA to bypass lock state |
| Unable to obtain mandatory device evidence | Do not run export until conditions are met |
| Token valid in format and expiration, but session revoked | Deny if enforcement point has received and applied revocation state |

Pseudocode for the decision flow:

```text
function handleSensitiveAction(request):
    context = verifyCredentialAndBindContext(request)
    require context.identityIsActive
    require context.sessionIsUsable
    require context.tenantAndResourceAreConsistent

    permission = loadEffectivePermission(context, request.action)
    require permission.allowsAction

    signals = loadRelevantSignalsWithFreshness(context, request.action)
    decision = evaluateCurrentPolicy(context, permission, signals)

    if decision.requiresAdditionalEvidence:
        return challengeWithoutExecutingAction(decision.requirements)

    if decision.deniesAction:
        recordDecisionWithoutSecrets(context, decision)
        return denied

    enforceDecisionScopeAndObligations(decision)
    revalidateAtExecutionBoundaryWhenRequired(context, decision)
    return executeWithinAuthorizedScope(request, decision)
```

The pseudocode describes responsibilities rather than a complete implementation. If a decision is cached or passed to another component, it must be bound to the exact principal, session, tenant, resource, action, and expiration. A contextless `ALLOW` result is insufficient for safe execution.

For privilege changes or critical writes, it may be necessary to check permission version or resource state right at the execution boundary. This reduces the risk of permissions being revoked after evaluation but before the change is written. The architecture still needs to specify consistency and actual latency rather than assuming all components update simultaneously.

## 7. Sessions, tokens, and revocation latency

### 7.1. An unexpired token does not tell the whole access story

An access token can remain unexpired after a principal's account or permissions change. If a resource server only verifies the token's signature and expiration, it may be unaware of a change that occurred after the token was issued.

Validating the token on every request is necessary under the credential model in use, but it does not automatically turn claims into current state. Roles snapshotted into a token at issuance may differ from effective roles at usage time.

Mechanisms that can be combined include:

- Appropriately short access token lifetimes to bound how long stale data is used.
- Server-side checks on session, permissions, or permission versions.
- Token status lookups according to the authentication system's mechanism.
- Ingesting revocation events to update lists of unacceptable sessions or credentials.
- Invalidating permission decision caches when relevant changes occur.

Each mechanism has its own cost, operational dependencies, and limitations. Looking up state yet caching the result for too long can also retain stale decisions. Short-lived tokens help bound a time window, yet they do not equal instant revocation within that window.

### 7.2. Specify what is being revoked

| Action | What it directly affects | What should not be assumed by default |
|---|---|---|
| Revoke an application session | The session managed by the application and points checking that state | Every access token across all services becomes invalid automatically |
| Revoke a refresh credential | Ability to obtain new credentials per the corresponding mechanism | Already-issued access tokens expire immediately |
| Revoke a role or membership | Effective permissions at the authorization management source | Every cache and token already received the change immediately |
| Block a device | Access tied to the device per binding and enforcement capabilities | Automatically locks the entire identity in all cases |

Revocation policy must match the capabilities of resource servers and existing access channels. If a service does not yet consume revocation events, document that limitation in the design and choose appropriate measures for sensitive data.

### 7.3. Reaction latency must be measurable

The reaction time of an event-handling path can be thought of as change detection time, change propagation time, and time for the enforcement point to apply the change. This is an operational analysis model, not a formula guaranteed for every architecture.

If an enforcement point only updates when a cache expires or when a token is refreshed, that waiting time also affects the remaining access window. Therefore, measure from when a state is established at the source to when a related request is actually denied at target services.

## 8. Long-lived connections and asynchronous tasks

Re-evaluating per HTTP request is not sufficient for every access pattern. A WebSocket connection, remote control session, or data download stream can continue long after initial establishment.

Designs must define checkpoints within that channel's lifecycle: when opening the connection, when starting a sensitive action, at evaluation intervals, or when receiving a revocation event. If open access must be cut off, the enforcement point must be able to locate and close the right channel.

With a data stream, revocation can only block actions or data not yet delivered within the system's capabilities. It does not claw back data the user has already downloaded or seen.

For export jobs or background processing, distinguish the authority of the requester from the authority of the executing workload. The system must specify whether the job needs to re-check the requester's permissions when starting execution or at subsequent milestones.

For example, a sensitive export may check permissions upon receiving the request, when the worker starts processing, and when the user downloads the result. Canceling a job does not automatically invalidate a download link issued earlier; result delivery mechanisms must have matching expiration and revocation designs.

## 9. Running scenario: state changes within a session

Lan logs into An Phu's document application. The device is managed, membership is active, and Lan has both read and export permissions.

| Time | Event | Expected behavior per example policy |
|---|---|---|
| T0 | Lan logs in successfully | Create session; still check resource permissions on subsequent uses |
| T1 | Lan reads a permitted document | Check tenant, read permission, and current conditions, then return data |
| T2 | Lan requests export; authentication evidence not fresh enough | Do not export yet; request additional authentication |
| T3 | Lan completes additional authentication | Re-evaluate permissions and conditions before running export |
| T4 | Device source reports device no longer meets mandatory conditions | Update state; block actions requiring that condition once enforcement point applies change |
| T5 | Lan's account is locked | Deny access per revocation mechanism; handle open sessions and channels within system support |

If event T4 only appears on a dashboard while the export API continues allowing requests indefinitely, the enforcement loop is incomplete.

If Lan completes MFA at T3 while export permission was revoked in the meantime, the right outcome is still to deny export. A fresh authentication does not restore a removed permission.

If a document already finished downloading at T1, the system cannot treat locking the account at T5 as deleting the copy sitting on the device. Continuous verification limits subsequent access; protecting data after delivery requires other controls suited to the product.

## 10. When signal sources or policy services fail

Continuous verification introduces additional dependencies that must be operated. The device status source may be slow; revocation events may arrive out of order; the policy evaluation component may become unreachable.

The design must specify handling beforehand for each action category:

- For actions requiring mandatory evidence without sufficiently fresh evidence, do not execute that action.
- For less sensitive actions, policy may permit using cached evidence or decisions within a specific bound, if the risk level has been explicitly accepted.
- Do not automatically convert check failures into `ALLOW` for all actions.
- Do not let an expired cached decision become unlimited access when dependent systems fail.

An emergency access mechanism, if any, must be designed separately with scope, accountable parties, duration, and auditing. It should not be an implicit fallback behavior that any caller can trigger by causing a verification service to fail.

Useful metrics include signal freshness at decision time, revocation application time at target services, cached decision rate, actions blocked due to missing signals, and enforcement points that have not yet received the current policy version.

Audits should record principal, tenant, action, required resource or scope, outcome, reason, and relevant policy version or evidence. Do not store passwords, full tokens, or excessive sensitive data just to explain a decision.

Collecting more signals does not automatically make a policy better. Data must be minimized to its purpose, access to signals protected, and processes established for when bad signals wrongly block legitimate users.

## 11. Applying to workload identity

Continuous verification is not only for humans. An order-processing service or export worker also has an identity, credentials, permissions, and deployment state that can change.

For example, an export worker may only read a dataset for one tenant within a specific task. Being inside the internal network does not replace checking workload identity, target service, tenant, and task permissions.

Checks may include valid credentials, active workload permissions, appropriate token or attestation scope, and deployment configuration meeting organization policy. When using runtime environment evidence, the source and freshness of that evidence must also be verified.

Workloads do not resolve step-up authentication by showing an MFA dialog. Instead, the system may require fresh credentials via a designed mechanism, re-evaluate permissions, block the task, isolate the workload, or require an authorized operator to handle it via a separate operational process.

Credential rotation supports secret lifecycle management but does not replace permission checks. A newly issued credential can still carry overly broad scope or be used for an out-of-task action.

## 12. Misconceptions and self-check questions

**"Continuous verification means prompting MFA constantly."** Many checks occur server-side without requiring user interaction. MFA is only one kind of authentication evidence.

**"Tokens are checked on every API, so permissions are always fresh."** Tokens may contain state from issuance time. You must examine how the resource server learns of permission changes or revocations.

**"A compliant device can access every resource."** Device state only satisfies one condition; it does not replace business permissions, tenant, or resource scope.

**"Detecting risk means access is already protected."** There must be a propagation path and enforcement point applying the new decision.

**"Revoking the refresh credential breaks all old tokens immediately."** The validity of already-issued access tokens still depends on how resource servers verify and ingest revocations.

**"Continuous verification guarantees zero latency."** Every architecture has limits in state propagation, caching, in-flight processing, and channel termination. Those limits must be measured and managed.

Self-check questions:

1. Why is a fresh MFA check not enough to permit an operation whose permission was revoked from the principal?
2. What is the difference between `UNKNOWN` and a condition-met state when a signal source is unreachable?
3. When an account is locked, which components must receive or look up the state so subsequent requests are denied?
4. What re-evaluation points do an open WebSocket or a queued export job need?
5. How can you measure the elapsed time from a revocation event at the source until the target API actually blocks access?

Continuous verification maintains the link between current evidence, policy, and executed actions. Its value lies in the ability to change decisions as state changes, with clearly defined scope and latency for each type of access.
