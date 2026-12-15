# Identity signal

## 1. Identity signals are inputs to access decisions

An **identity signal** is an observation or assertion concerning a principal's identity, authentication state, permission relationships, or activity. In Zero Trust-oriented IAM, systems use these signals to evaluate access requests rather than implicitly trusting an entire session after a single login.

Examples:

- Which issuer authenticated the identity.
- Whether the account is currently active or disabled.
- Which method the user just authenticated with and how long ago.
- Whether tenant membership remains valid or has been revoked.
- Whether a credential or session is tied to a compromise alert.
- Whether a workload holds the right service identity and permissions granted for its running environment.

Signals are not the decision itself. An anomalous login alert may lead to additional verification, action restrictions, or denial depending on policy. Conversely, a strong authentication event does not automatically grant read permission to data the user is not yet allowed to access.

Conceptually:

```text
Request: principal X wants action Y on resource Z
  + identity signals
  + device and environment context
  + resource attributes
  + current policy
  → decision and enforcement conditions.
```

In this article, "principal" can be a user or a workload. Not every user signal applies to workloads, and vice versa.

## 2. Distinguishing easily confused information

| Concept | Example | Meaning and limitations |
| --- | --- | --- |
| Identifier | Internal ID or subject from an issuer | Indicates which principal is referenced; a self-declared ID string does not prove identity |
| Credential | Password, private key, access token | Mechanism verified to prove or exercise rights; raw credentials should not be collected as telemetry |
| Authentication evidence | Authentication result from a trusted source | Shows an authentication process satisfied specific conditions |
| Permission signal | Membership, role assignment, grant | Shows permission scope per source and evaluation time |
| Risk signal | Signs of session hijacking | Estimate or alert needing interpretation by source and confidence |
| Access decision | Allow, deny, require supplementary step | Policy outcome applied to a specific action and scope |

An access token with a valid signature can provide multiple trustworthy signals from the issuer. However:

- A valid signature does not make a token intended for another API valid for the current API.
- Role claims may reflect state at token issuance time, not permission state right now.
- A tenant claim does not by itself prove the target resource belongs to that tenant.
- An unexpired token does not prove the account or session has not been revoked if the verification mechanism does not check that change.

Similarly, an `mfa=true` field sent by the client itself is not evidence the user completed MFA.

## 3. Common groups of identity signals

### 3.1. Identity and account lifecycle

This group answers "who is this and is the identity still permitted to operate?".

Examples:

- Identity source and mapping to an internal principal.
- Account state: active, locked, disabled.
- Employment or partner relationship per authoritative source.
- Active tenant and membership status.
- Credential enrollment or revocation state.
- Recent sensitive changes such as account recovery or enrolling a new authentication method.

An email address is merely an attribute. Two issuers may supply the same email yet represent two independent identities. In identity federation, preserve identifier and issuer per the designed mapping model instead of merging accounts solely on matching emails.

"Email verified" is also not equivalent to "current employee" or "has tenant admin permissions."

### 3.2. Authentication and session

This group describes how the identity was authenticated and the state of the session:

- Authentication method used.
- Assurance level asserted by the authenticating party.
- Timestamp of authentication.
- Whether the current session remains valid.
- Whether additional authentication was completed for a sensitive action.
- Whether the session is flagged for re-verification or revocation.

Some protocols and providers express details through claims like `auth_time`, `amr`, or `acr`. Usage must follow the issuer's contract. Do not treat values or interpretations across all IdPs as identical without explicit mapping.

"User has MFA enrolled" differs from "current session used a method satisfying policy." A newly added method during account recovery may also require different handling under organization policy.

### 3.3. Permissions and access relationships

This group includes membership, role assignments, scopes, ownership relationships, sharing grants, and time-bound delegations.

Example:

```text
principal=user_lan
tenant=tenant_a
role=REPORT_READER
membership=ACTIVE
```

The signal above must not become permission to read reports in tenant B. Scopes or roles must remain paired with relevant tenant, resource, environment, and time bounds.

A strongly authenticated identity can still lack entitlement for the target resource. The right outcome then is not granting access—not repeatedly prompting MFA only to eventually allow.

### 3.4. Identity activity and risk

Examples:

- Login from an unusual location or activity profile.
- Indicators of leaked credentials from a trusted detection source.
- Multiple anomalous actions tied to the same principal or session.
- Sensitive operations immediately following credential changes or account recovery.
- Signs of token use inconsistent with designed binding mechanisms.

These signals often carry false positives or gaps. Network location shifts may come from VPNs, cellular networks, or routing infrastructure. An uncommon action does not by itself prove account compromise.

Conversely, having no alerts does not prove an identity is safe. Detection systems may lack data or not yet recognize the behavior.

### 3.5. Workload identity

For workloads, signals may include:

- Verified service or application identity.
- Environment, namespace, or deployment the identity was issued to.
- Credential issuer and lifetime.
- Enrollment, key rotation, or revocation status.
- Grants to specific APIs, tenants, and resources.
- Workload provenance details when an appropriate attestation mechanism exists.

An authenticated workload does not automatically have authority to represent every user or access every tenant. Acting-on-behalf-of-user delegation must be modeled separately.

Do not apply "enter MFA" requirements to a background process as though it were an interactive user. Use conditions appropriate to the principal type and action.

## 4. Signals need provenance, scope, and timestamps

### 4.1. Which source has authority to assert what?

| Illustrative source | Can supply | Should not be inferred automatically |
| --- | --- | --- |
| IdP or authentication service | Authentication outcome, method, issuer, session | All business permissions of all tenants |
| Identity registry | Principal and identity state | Caller currently possesses credentials if unauthenticated |
| Membership or entitlement source | Relationships and permissions within managed scope | Permissions outside assigned tenant or resources |
| HR system | Employment relationship status per data contract | Immediate per-API permissions |
| Risk detection system | Alerts and detection context | Definitive conclusions for every session |
| Workload registry | Deployment identity and service grants | Arbitrary authority on behalf of users |

A source may be trustworthy for one attribute type yet lack authority for another. An IdP configured for tenant A is not automatically allowed to assert administrative roles in tenant B.

Client-asserted signals can help detect anomalies or trigger extra checks, yet they should not become evidence to expand permissions on their own.

### 4.2. Signal record model

Example internal schema:

```json
{
  "signal_id": "sig_72a",
  "principal_id": "user_lan",
  "tenant_id": "tenant_a",
  "session_ref": "session_91",
  "signal_type": "MEMBERSHIP_STATE",
  "value": "ACTIVE",
  "source": "membership-service",
  "observed_at": "2026-01-15T08:00:00Z",
  "received_at": "2026-01-15T08:00:02Z",
  "valid_until": "2026-01-15T08:05:00Z",
  "source_version": 18,
  "evidence_ref": "membership_change_18"
}
```

Fields and durations are illustrative only; this is not a mandatory exchange standard.

Factors to identify include:

- **Principal:** which principal the signal belongs to, and whether identity mapping has been verified.
- **Scope:** global, one tenant, one session, one credential, or one grant.
- **Source:** which component issued it and by what mechanism it is authenticated.
- **Time:** when observed, when received, and until when usable.
- **Evidence or version:** how to trace and handle update ordering.
- **Certainty:** whether the value is authoritative state or merely a risk estimate.

Not every signal needs the same field set, yet missing required details must not be filled in with favorable assumptions.

## 5. From signals to enforced decisions

A conceptual flow:

```mermaid
flowchart TD
    A[Access request] --> B[Authenticate principal and credential]
    B --> C[Identify tenant, resource, and action]
    C --> D[Fetch signals from appropriate sources]
    D --> E[Verify source, scope, and freshness]
    E --> F[Evaluate permissions and contextual policy]
    F --> G[Enforce decision and conditions]
    G --> H[Audit and ingest changes]
    H --> D
```

Components can reside inside the same application or be separated into services. What matters is that signals only provide protection when decisions are applied where resources are accessed.

If the decision engine requires additional authentication while the API still returns data before receiving the authentication result, policy has not been enforced.

Similarly, marking a session revoked in a central system does not guarantee all resource servers have stopped accepting tokens from that session. Architecture must have mechanisms to propagate and enforce changes.

### 5.1. Define mandatory conditions before scoring risk

A policy may establish conditions:

```text
Account is active.
Credential or session is not revoked per applicable mechanism.
Principal has permission for target tenant, action, and resource.
Mandatory authentication evidence is verified.
```

These conditions must not be overridden simply because another composite score looks "good."

For example, a user with a steady login history who has been disabled still cannot access. Having MFA and a compliant device does not compensate for lacking tenant membership.

If using a scoring model, clearly separate hard conditions from signals used to tune risk. Also avoid double-counting the same evidence: two alerts from one underlying event are not necessarily two independent observations.

### 5.2. Common policy outcomes

| Scenario | Potentially appropriate policy action |
| --- | --- |
| Active identity, valid permissions, evidence meets requirements | Allow within specific scope and duration |
| Sensitive action needs fresher or stronger authentication | Require additional authentication |
| Has permission yet risk signal warrants extra check | Pause, restrict, or request verification per design |
| Account, membership, or grant revoked | Deny within exact revoked scope |
| Credential identified as no longer acceptable | Deny and handle related session per procedure |
| Missing mandatory evidence | Do not grant access based on unverified conditions |

Do not assume every alert disables the entire account. Responses should consider confidence, affected scope, action sensitivity, and incident procedures.

On the other hand, do not merely display a warning in a dashboard while the system keeps allowing actions policy required blocking.

### 5.3. Supplementary authentication must bind to exact context

Suppose an export request requires more recent authentication. The supplementary authentication result must be verified and bound to the appropriate session or request flow.

Never accept a client-sent `step_up_completed=true` field. Nor use a result from another session without a verified binding mechanism.

If policy grants a temporary window for sensitive actions, define the scope and lifetime of that window. Completing one challenge should not leave every sensitive action permitted indefinitely.

## 6. Decision example for downloading sensitive reports

Java-style pseudocode:

```java
Decision authorizeReportExport(AccessRequest request) {
    Principal principal =
        authentication.requireVerifiedPrincipal(request);

    IdentityState identity =
        identitySignals.requireUsableIdentityState(principal);

    if (!identity.isActive()) {
        return Decision.deny("IDENTITY_NOT_ACTIVE");
    }

    AccessContext context = accessContext.requireAuthorizedScope(
        principal,
        request.tenantId(),
        request.resourceId()
    );

    permissions.require(context, "report.export");

    SessionState session =
        identitySignals.requireUsableSessionState(principal, request);

    if (!session.isAllowed()) {
        return Decision.deny("SESSION_NOT_ALLOWED");
    }

    RiskState risk = identitySignals.riskFor(context, session);

    if (policy.requiresDenyFor(risk, context.action())) {
        return Decision.deny("IDENTITY_RISK_BLOCKED");
    }

    AuthenticationEvidence evidence =
        authentication.evidenceFor(session);

    if (!policy.authenticationSatisfied(evidence, context.action())) {
        return Decision.requireStepUp("RECENT_AUTHENTICATION_REQUIRED");
    }

    return Decision.allowUntil(
        policy.earliestRelevantExpiry(identity, context, session, evidence)
    );
}
```

This is illustrative code, not a complete program. The `requireUsable...` methods imply source, scope, and freshness checks per design.

Points to note:

- Principal comes from authentication, not a self-declared ID in the body.
- Global state and per-tenant membership state may come from two different sources.
- Business permissions are checked independently of authentication signals.
- Policy must define how to handle undetermined risk; do not convert it into low risk automatically.
- The `allowUntil` result must be applied by the enforcement point.
- If significant changes occur before expiration, the system may need to re-evaluate sooner.

Querying every source directly on every request is not always necessary. Caches, tokens, or aggregated state may be used, provided freshness and update mechanisms meet the target of the protected action.

## 7. Freshness, events, and permission revocation

### 7.1. Accurate yet stale signals can still yield wrong decisions

Example:

```text
09:00  Lan has active membership in tenant A.
09:01  Lan receives an access token.
09:05  Membership in A is revoked.
09:06  Lan uses the old token to read A's data.
```

If the API trusts only the 09:01 membership snapshot, the 09:06 decision may fail to reflect the change.

The design must determine:

- How quickly revoked permissions must take effect.
- Which source notifies of changes.
- Which services cache old state.
- Which tokens or sessions must be handled.
- By what mechanism enforcement points learn of changes.

Short-lived access tokens can bound the window of stale state usage, yet they do not create instant revocation. A permission-version claim also does not help if the API does not compare it against the current version.

### 7.2. Handling delayed, duplicate, or out-of-order events

A system receiving identity lifecycle events must anticipate:

```text
Event version 18: membership revoked.
Later receives version 17: membership was active.
```

Never let an older update reactivate membership outside authorized workflows.

Source versions, sequence numbers, and event IDs for deduplication may be needed, along with resync mechanisms when missing events are detected. Exact methods depend on the data source and consistency contract.

Timestamps are helpful, yet clocks must not be assumed perfectly synchronized. Understand whether a timestamp represents observation time, effective change time, or event emission time.

The event ingestion channel must also authenticate sources and protect integrity per designed mechanisms. An external request asserting "this user has admin rights" must never become a trustworthy entitlement update.

### 7.3. Caches must not lose scope

Signal or decision caches may require dimensions:

```text
principal + tenant + session or credential
+ action or resource group
+ policy version + source version + validity time.
```

Not every system needs this exact key set, yet it must cover all attributes affecting the outcome.

Lan's membership A must not stand in for membership B. A revoked state for one session does not necessarily mean all other sessions are revoked, unless policy or the event specifies that scope.

## 8. Missing, conflicting, or failing signal sources

Distinguish states backed by evidence from states lacking information:

```text
ACTIVE:       authoritative source confirms active.
DISABLED:     authoritative source confirms disabled.
UNKNOWN:      insufficient information to conclude.
STALE:        information exceeded usable limit.
ERROR:        collection or verification error.
```

The list above illustrates account states; each signal type may use a different model.

Receiving no alert does not equal receiving a "safe" confirmation. Being unable to reach the membership service does not mean the user is a member.

When a mandatory condition cannot be verified, the system should not grant permissions as though that condition passed. It may return a temporary error, require refreshing evidence, or permit a less sensitive feature if that feature has its own policy.

For supplementary risk sources, organizations can specify degraded operation rules while keeping mandatory authentication and authorization checks intact. When using the most recent data, limit age, permitted actions, and when the exception expires.

When two sources conflict, establish authority rules. Do not simply pick the more favorable value or the last-received record. Never let a weak source reverse a revocation state from an authoritative source.

## 9. Observing decisions without exposing credentials

To investigate why a request was allowed or blocked, audits should link:

- Affected principal and tenant.
- Session or credential via an appropriate reference.
- Action and resource.
- Decision and reason code.
- Signal sources or evidence used.
- Policy version and evaluation timestamp.

Example:

```text
principal_id=user_lan
tenant_id=tenant_a
session_ref=session_91
action=report.export
decision=STEP_UP_REQUIRED
reason=AUTHENTICATION_TOO_OLD
identity_state_version=24
policy_version=export-v3
request_id=req_381
```

Do not log passwords, private keys, access tokens, or refresh tokens. For risk or user-behavior data, restrict read access, usage purposes, and retention periods.

Collect attributes serving policy rather than replicating full activity history into every service. A service may only need a status outcome plus an evidence reference, not every sensitive detail from the detection system.

Decisions based on risk estimation also need explainability and review when wrong. One signal can trigger duplicate alerts; observing provenance prevents treating them as multiple independent pieces of evidence.

User messages should suffice for them to know the right next step without exposing credentials, details of other accounts, or sensitive detection logic.

## 10. Test scenarios to include

| Scenario | Required outcome |
| --- | --- |
| Client self-sends MFA-completed claim in body or header | Not treated as trustworthy authentication evidence |
| Token with valid signature yet wrong issuer or audience per API contract | Not used as basis to grant permissions |
| User has MFA enrolled yet session fails action requirement | Policy does not equate enrollment with session evidence |
| Strong authentication yet no target tenant membership | Denied for lacking scoped permission |
| Account disabled even though historical risk is low | Identity state condition still enforced |
| Membership A revoked while B stays valid | Scoped revocation per event and policy |
| New revocation event arrives before old active event | Old record does not unlawfully restore permissions |
| Same event received multiple times | No unintended duplicate state changes or grants |
| Cache holds pre-change state | Updated or invalidated within defined target |
| Mandatory signal source unresponsive | Unknown state does not auto-convert to allow |
| Unusual location alert caused by legitimate VPN | Handled per confidence and policy, with proper review path |
| No risk alerts present | Other authentication and authorization checks are not skipped |
| Workload has valid credentials yet requests ungranted tenant | Permissions not expanded solely from successful authentication |
| Decision requires supplementary authentication | API does not return resource before condition is satisfied |
| Session revoked while token remains unexpired | Behavior matches published revocation mechanism and latency target |

Identity signals create value when the system clearly knows whom a signal describes, within what scope, asserted by which source, and until when it remains usable. Zero Trust decisions must combine that evidence with current permissions and enforce at the resource; a collection of claims or alerts that does not properly shape access decisions does not yet form complete protection.
