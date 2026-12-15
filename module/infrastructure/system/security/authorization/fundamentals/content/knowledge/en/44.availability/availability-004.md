# Emergency access: Emergency authorization when the authorization system fails

## 1. What is emergency access and why is it needed?

In the **Availability** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, **emergency access** (often called **break-glass access**) is a **pre-prepared, bounded, controlled, and monitored** mechanism allowing designated people or services to execute **a minimal required set of actions** when normal access paths are unusable or during an urgent incident requiring immediate intervention.

Suppose a SaaS platform suffers a severe outage: the centralized login service is disrupted right when the operations team needs to pause a job leaking data. If every administrative privilege depends on that same broken identity provider, on-call staff cannot reach the control plane. However, a "backdoor permitting everything whenever login fails" turns an availability outage into an **administrative takeover vulnerability**. Emergency access must satisfy two requirements simultaneously:

1. **Availability:** genuinely responsible personnel have a working path to execute critical actions when normal dependencies go down.
2. **Security:** unauthorized actors remain blocked; emergency rights **do not** automatically expand into permanent, cross-tenant, or unauditable access.

Another scenario is when the PDP (**Policy Decision Point**) or attribute/ACL store is unavailable. Normal APIs cannot determine whether a user is permitted or not. **The default behavior for protected actions remains fail closed**; a separate emergency path may operate only if a **pre-approved policy, trusted identity, bounded scope, independent evaluation capability, and designed audit/recovery mechanisms** exist.

**Emergency access is not "any authorization error yields PERMIT."** It is a **specialized authorization flow** with explicit subject, action, resource, context, and risk conditions; it must still be enforced at a server-side **PEP (Policy Enforcement Point)**.

### Learning objectives

After this lesson, learners can:

1. Distinguish emergency access, standing administrative privileges, just-in-time (JIT) elevation, and standard failover mechanisms.
2. Design the threat model, scope, custodians, activation flow, TTL, and revocation of emergency privileges.
3. Determine handling paths when the IdP, PDP, policy store, network, or audit sink fails without introducing fail-open paths.
4. Bind emergency grants to identity, tenant, action, resource, session, reason, timestamp, and obligations.
5. Design auditing, monitoring, alerting, and post-incident review—even under bounded degraded/offline modes.
6. Practice code contracts, state machines, tests, drills, and residual risk assessment.

## 2. How does emergency access differ from related mechanisms?

| Mechanism | Purpose | Usage conditions | Key distinction |
| --- | --- | --- | --- |
| **Routine access** | Daily business permissions | Normal login, RBAC/ABAC/ACLs | Requires no special incident mechanism |
| **Privileged access management (PAM)** | Controls privileged access | Privileged workflows and policies | May support, but is not identical to, emergency access |
| **Just-in-time (JIT) access** | Grants temporary permissions on demand | Planned requests/approvals | Does not necessarily involve an outage |
| **Break-glass/emergency access** | Recovers or protects systems during emergencies | Defined incidents/emergency conditions | Dedicated scope, strict monitoring/post-incident review |
| **Disaster recovery (DR) access** | Restores infrastructure/data after disasters | Loss of site, region, database, or service | May use emergency credentials plus infrastructure recovery |
| **Business continuity** | Sustains critical business operations | Failover processes, temporary operations | Does not automatically permit dropping authorization |
| **Fail-open** | Continues processing regardless of authorization failure | PDP/IdP/ACL failures | Not a safe emergency access strategy |
| **Fail-closed** | Does not execute when permissions cannot be determined | Authorization unavailable | Safe default; may reduce availability |

For example, an administrator needing elevated permissions for two hours to apply a maintenance config change is likely **routine JIT elevation**. When the IdP disconnects and a pre-prepared standby operations account is used, the activation flow may be **emergency access**. Both require auditing, TTLs, and least privilege; emergency access demands higher resilience against dependency failures.

### No "default superuser" for every situation

Designs featuring "a shared root account, no MFA, unlimited privileges, password stored in a wiki" create both takeover risks and non-attribution. Conversely, emergency accounts may be necessary in some infrastructure layers, provided compensating controls exist: separate identity sources, tight custody, strong authentication where feasible, restricted operations, session recording, TTLs, and post-use rotation.

## 3. Threat model: What can break or be abused?

Emergency access exists because of **availability failures**, yet it becomes an extraordinarily sensitive asset itself. The threat model should analyze both genuine outages and attackers attempting to trigger emergency mode intentionally.

| Threat | Scenario | Consequence | Controls |
| --- | --- | --- | --- |
| IdP/SSO outage | Cannot log in with regular accounts | Inability to handle incidents | Dependency-isolated emergency identity path |
| PDP/policy outage | Cannot compute PERMIT/DENY | Operational stall or fail-open if mis-coded | Fail closed, verified local emergency policy |
| Credential theft | Attacker steals emergency key | Privilege escalation | Vault/HSM, hardware MFA, monitoring, rotation |
| Fake emergency | Caller self-declares `incident=true` | Bypasses approval | Trusted incident authority/activation |
| Excessive scope | Emergency role spans all tenants/actions | Widespread leak or destruction | Narrow capabilities, scoped policies, guardrails |
| Self-approval | Requester approves their own emergency access | Violates separation of duties | Dual control where feasible, independent post-audit |
| Stale grant | TTL expired or revoked, yet privileges persist | Prolonged privileged access | Bounded expiry, revocation checks |
| Audit disabled | Access granted without recording actions | Zero forensics, hard to detect abuse | Durable local spool, reconciliation, alerts |
| Break-glass as backdoor | Service skips authz by default on errors | BFLA/cross-tenant breach | Dedicated code path, non-fail-open PEP |
| Replay/forgery | Reusing approvals/tokens across sessions | Bypasses one-time constraints | Bound grants/nonces/operations, replay checks |
| Availability attack | Attacker floods PDP to trigger emergency mode | Activates an easily abused path | Emergency mode never auto-enables on timeouts |
| Policy drift | Local emergency policy becomes outdated | Stale decisions, excessive scope | Signed/versioned emergency policies, drills |

**Never confuse "service is failing" with "caller holds emergency authorization."** An outage is a contextual condition, not a source of privilege. Any person or workload executing an emergency action must still hold a verified identity and valid grant bound to system-trusted context.

### Security invariants

- Only **pre-identified/pre-authorized principals** or those granted access via a controlled emergency workflow may use the path.
- Emergency grants carry explicit **action/resource/tenant scope, expiration, and justification**.
- **Default deny** still applies to all actions lacking a valid emergency grant.
- **Tenant isolation and object ACLs** never vanish just because a caller's role is named Emergency.
- Defined obligations (step-up, dual approval, auditing) must still be satisfied or covered by **approved compensating controls**.
- Expiration, revocation, or incident closure must remove access from execution paths within committed guarantees.
- The system must identify **who actually acted**, not merely a shared account name.

## 4. Choosing which scenarios qualify for emergency access

Scenarios requiring preparation can vary significantly:

| Scenario | Minimal actions typically needed | What never to default to |
| --- | --- | --- |
| IdP/SSO outage | Access standby operations console, restore configuration | Letting everyone log in without identity checks |
| PDP unavailable | Pre-approved minimal controls; keep other APIs failing closed | Allowing every request when undecidable |
| Bad policy locks out admins | Trigger policy revision rollback via safe channel | Manually editing policies without audit trails |
| Active data leak detected | Pause export/webhook flows or disable integrations | Granting full data-read access to emergency users |
| Region/site outage | Fail over/restore from standby infrastructure | Using stale replica data indefinitely for sensitive grants |
| Lost operational access due to config error | Restore verified minimal memberships/permissions | Granting GlobalAdmin to any support account |
| Tenant locked out | Scoped recovery support for the requesting tenant | Support holding permanent access to all customers |

### Not every incident needs data-read privileges

When unauthorized data exfiltration is suspected, the safe action is usually **pausing an export pipeline or revoking tokens**, not opening read access to all reports. Emergency capabilities should prioritize verifiable **containment and recovery operations**, such as:

~~~text
ALLOW emergency:pause-export for tenant=A, incident=INC-42
ALLOW emergency:disable-integration for integration=IG-7
ALLOW emergency:rollback-policy for approved revision pair
DENY  emergency:download-all-customer-data
DENY  emergency:grant-unbounded-platform-admin
~~~

This list is a design example, not an auto-applied policy. Actual required permissions depend on the product and its approved incident response plan.

## 5. Classifying emergency paths by dependency independence

An architecture cannot rely entirely on the very system assumed to be broken.

~~~mermaid
flowchart TD
    U[Emergency operator] --> E[Independent emergency authentication]
    E --> G[Emergency authorization gateway / PEP]
    G --> P[Trusted pre-provisioned emergency policy]
    G --> S[Scoped emergency controls]
    S --> T[Containment / recovery target]
    G --> L[Durable emergency audit / offline spool]
    L --> R[Central audit reconciliation on recovery]
    N[Normal IdP / PDP] -. Could be unavailable .-> G
~~~

Available strategies:

**A. Connected standby path:** Use an identity provider or PDP in another region/cluster with failover and equivalent policies. Fits infrastructures capable of rapid failover; must avoid overly stale permission replicas.

**B. Out-of-band control plane:** A dedicated emergency control plane with independent authentication and authorization supporting only a handful of operational actions. Fits scenarios where the primary control plane could be completely lost. Must isolate infrastructure privileges, prevent abuse, and protect the control channel.

**C. Pre-staged standby credentials/capabilities:** Emergency accounts or keys stored securely and released only via defined custody/quorum rules. Requires strict scope, TTLs, and rotation; needs alternatives if online vaults/approvals are also down.

**D. Local signed emergency policy:** A standby PEP evaluates pre-approved rules/versions without calling the primary PDP. Fits only when a trusted anchor, reliable attributes, and finite duration/scope exist. If a policy or role actually depends on unavailable attributes, never infer PERMIT from missing data.

You do not necessarily need all four. Evaluate each choice against **single points of failure**, permission control, consistency, auditing, and operational complexity.

### Independence matrix

| Component | If it fails | What the emergency path needs |
| --- | --- | --- |
| Primary SSO/IdP | Normal login impossible | Independent identity proof with equivalent protection |
| Primary PDP | Normal policy evaluation fails | Locally defined emergency action set or standby PDP |
| Directory/ACL | Attributes unavailable | No reliance on unverified claims; preauthorized scope |
| Network/region | Primary control plane unreachable | Out-of-band network / secondary region as feasible |
| Central audit sink | Cannot ingest events | Local append-only/durable queue if policy permits |
| Vault/KMS | Cannot fetch credentials/keys | Designed standby custody/quorum with restricted scope |
| Revocation authority | Current grant state unknown | Short `validUntil` bounds per approved risk; never claim instant revocation |

**Absolute independence is hard to achieve.** Document remaining shared dependencies and specify behavior if both primary and standby sources fail; whenever trustworthy identity/authority cannot be verified, there is no basis for PERMIT.

## 6. Designing emergency principals and scoped privileges

Never share a single **EmergencyAdmin = allow all** role. Instead model:

~~~text
subject:
  operatorId / service identity / custody identity
action:
  emergency:pause-export | emergency:restore-policy | ...
resource:
  incident-bound tenant, system, integration, policy revision
context:
  incidentId, activation window, approved scope,
  assurance level, origin/environment, emergency policy version
~~~

An example grant:

~~~yaml
grantId: eg-104
incidentId: INC-42
subjectId: operator-7
tenantScope: tenant-a
actions:
  - emergency:pause-export
  - emergency:resume-export
resources:
  - export-service:tenant-a
validFrom: 2026-11-28T09:00:00Z
validUntil: 2026-11-28T10:00:00Z
approvedBy:
  - oncall-security-2
  - incident-commander-4
reasonCode: ACTIVE_DATA_EXFILTRATION_CONTAINMENT
policyRevision: emergency-policy-v7
~~~

This is **illustrative data**, not a real issued grant. In production, `approvedBy` and `validUntil` must be attested by a trusted authority; clients must never submit a YAML object and receive permissions from it.

### Which dimensions should scope include?

| Dimension | Example | Risk if omitted |
| --- | --- | --- |
| Actor/credential | `operator-7`, hardware-bound key | Zero individual accountability |
| Action | `pause-export`, `rollback-policy` | A recovery grant becomes data-read access |
| Tenant/environment | tenant A, production | Emergency in A affects B, or staging/prod mix |
| Resource | export service A, revision 42 | Access spreads across all resources |
| Incident/purpose | `INC-42`, containment | Emergency rights used for routine work |
| Start/end | Short window with hard expiry | Immortal privileges |
| Assurance | Device/hardware MFA or custodians | Anyone knowing a password can abuse it |
| Risk/approval | Quorum and risk tier | Unreviewed self-activation |
| Policy version | `emergency-policy-v7` | Unknown which rules authorized the action |

**Never set long TTLs "just in case."** Lifetimes should strictly match the objective, with renewals requiring documented justification and re-evaluation of authority. Expired grants must be rejected immediately under the emergency path's clock/consistency policy.

## 7. Strong authentication, custody, and dual control

An emergency access path requires both **availability and forgery resistance**. If it shares the exact dependencies of a broken IdP, it cannot aid recovery. If its protections are dramatically weaker, it becomes an attacker's preferred entry vector.

### Mechanisms that work together

- **Dedicated emergency identities:** separate identities distinct from regular personal accounts to avoid primary SSO/role coupling.
- **Phishing-resistant MFA / hardware credentials** where infrastructure permits, with fallback plans if one device/custodian is unavailable.
- **Dual-control credential vaults:** two independent people participate in releasing secrets/credentials when policy demands.
- **Isolated HSM/KMS or key custody:** for offline-signed designs, keys operate strictly inside trusted hardware/authorities.
- **Session recording / command logging:** aids investigation while scrubbing sensitive data.
- **Network restrictions:** constrain via an out-of-band management plane or controlled bastion, without treating IP addresses as authentication.
- **Personnel readiness:** multiple trained custodians with coverage for holidays/unreachability; never rely on a single secret holder.

### Two-person approval during an active incident

"Two-person approval" raises security yet can hurt availability if both approvers rely on the same failing phone/IdP system. A strong design specifies an **achievable degraded quorum**, alternate rosters, independent authentication, strict time bounds, and mandatory post-incident audit.

For **non-destructive containment actions**, policy might permit a single authorized operator accompanied by immediate alerts and post-incident review. For **irreversible operations or broad data-access expansion**, stronger quorum may still be mandatory—or the action disallowed in emergency mode altogether. This is an organization-approved risk choice, not a generic rule.

### Never use shared credentials without accountability

If technical constraints force a shared infrastructure account, custody systems must record **who checked out access**, session ID, device, duration, and every command/action, followed by post-incident rotation/revocation. Never log merely "root logged in" with no way to trace which engineer acted.

## 8. Activation workflow: Incidents must be verified conditions

An activation state model:

~~~mermaid
stateDiagram-v2
    [*] --> PREPARED
    PREPARED --> REQUESTED: Operator declares incident and scope
    REQUESTED --> CHALLENGED: Verify identity/assurance
    CHALLENGED --> APPROVED: Sufficient authority/quorum
    CHALLENGED --> REJECTED: Invalid
    APPROVED --> ACTIVE: Issue short-lived capability
    ACTIVE --> EXPIRED: Timed out
    ACTIVE --> REVOKED: Revoked early
    ACTIVE --> COMPLETED: Containment/recovery finished
    COMPLETED --> REVIEWED: Reconcile audit + post-incident review
    EXPIRED --> REVIEWED
    REVOKED --> REVIEWED
    REJECTED --> [*]
    REVIEWED --> [*]
~~~

**PREPARED** means the emergency path was configured and drilled beforehand. Do not invent new root accounts mid-outage while the identity system is down and lacks an independent verification authority.

### Operational flow

1. Verify a recognized incident or pre-designed trigger condition; record incident ID and rationale.
2. Operator requests **minimal action/resource/tenant scope**, stating target and timeframe.
3. Emergency service authenticates the operator using mechanisms independent of the failing primary dependency.
4. Check authority, SoD/quorum, or pre-approved exception procedure.
5. Issue a **non-escalatable capability/grant**, time-bounded and bound to the incident.
6. Emergency PEP verifies capability, tenant, target, action, and validity on **every command**.
7. Persist durable audits and emit alerts; if central sink fails, use the designed offline spool.
8. Once resolved, revoke/expire grants, close sessions, rotate credentials if needed, and run post-incident review.

### Never auto-activate on PDP errors

A dangerous anti-pattern:

~~~typescript
// Unsafe: every caller gets authorized when the PDP fails.
try {
  return await pdp.evaluate(request);
} catch {
  return { kind: "PERMIT" };
}
~~~

The right pattern separates **normal authorization failures** from the **emergency authorization path**. When the PDP fails, normal requests must not execute. Only requests **authenticated via emergency identity and carrying a valid grant** are evaluated under the emergency policy for allowed actions.

## 9. Enforcing PEP/PDP boundaries in emergency mode

A sound emergency access mechanism does not flip a server-wide **authorizationDisabled=true** flag. It runs through a **dedicated entry point or policy domain** enforced server-side:

~~~mermaid
flowchart TD
    A[Incoming operation] --> B{Emergency endpoint/action?}
    B -- No --> C[Normal PEP -> normal PDP]
    C --> D{Valid normal Permit?}
    D -- Yes --> E[Execute normal scoped action]
    D -- No/Unavailable --> F[Fail closed]
    B -- Yes --> G[Verify emergency identity and signed grant]
    G --> H{Incident, TTL, tenant, action, resource valid?}
    H -- No/Unknown --> F
    H -- Yes --> I[Emergency policy PEP: mandatory guardrails]
    I --> J{Approval/obligations/audit satisfied?}
    J -- No --> F
    J -- Yes --> K[Execute narrowly scoped recovery action]
    K --> L[Durable outcome audit + reconciliation]
~~~

**An emergency session does not turn regular endpoints into emergency endpoints.** Holding `emergency:pause-export` does not grant `report:read`, `report:export`, or `user:grant-role`. Even if APIs share bearer tokens, tokens must carry explicit audience/action/scope, and every PEP must verify the exact action.

### Mandatory guardrails

Even in emergency mode, the following must never be overridden by an arbitrary Permit:

- Distinguish **administrative tenant** from **target resource tenant**; cross-tenant exceptions require explicit grants.
- Forbid modifying policies, role grants, or key material outside approved actions.
- Resolve target resources from trusted sources; never trust client-asserted owner/tenant fields.
- Verify strong authentication/capability provenance and expiration.
- Data scopes and audit obligations never disappear.
- If grant validity is unknown, **never accept it** merely because an incident is active.

Containment actions like pausing a service can be built as a **minimal control plane**, reducing reliance on dynamic attribute lookups. Still, their scope must be pre-bounded—never a miniature PDP with arbitrary permissions.

## 10. Policy-as-code for emergency access

To avoid improvising from memory during crises, define **emergency policies** in testable, versioned, approved structures. Policies must specify **permitted actions**, **activation conditions**, **obligations**, **non-overridable limits**, and **termination rules**.

Illustrative DSL/YAML example (not syntax of any specific engine):

~~~yaml
policyId: emergency-operations
policyVersion: emergency-v7
defaultDecision: DENY
approvedEnvironment: production
identityIssuers:
  - verified-emergency-identity-authority
requirements:
  - verifySignedCapability
  - validateAudienceAndIssuer
  - validateIncidentBinding
  - validateExpiryAndNotBefore
  - verifyOperatorIsAllowedByEmergencyRoster
  - enforceTenantAndResourceScope
  - recordDurableAuditOrBlock
rules:
  - id: pause-tenant-export
    action: emergency:pause-export
    resourceType: tenant-export-controller
    effect: PERMIT
    conditions:
      incidentType: data-exposure
      operatorAssurance: strong
      maxGrantAgeMinutes: 60
    obligations:
      - emitHighPriorityAlert
      - appendEmergencyAudit
  - id: rollback-policy
    action: emergency:rollback-policy
    resourceType: policy-binding
    effect: PERMIT
    conditions:
      incidentType: authorization-outage
      approvedRollbackTarget: true
      requiresIndependentApproval: true
    obligations:
      - verifyArtifactDigest
      - appendEmergencyAudit
      - schedulePostIncidentReview
~~~

Each **condition** must bind to a trusted source. For instance, **operatorAssurance** is verified by the emergency authentication mechanism, never read from the request body; **approvedRollbackTarget** is proved via artifact digests and an authorized target list, never a client-sent boolean.

### Rules for trustworthy emergency policies

1. Carry a **version/artifact digest**, reviewed and published via an independently authorized pipeline.
2. Enforce **default deny** both when no rule matches and when rules return UNKNOWN.
3. Keep a **small action vocabulary**, avoiding uncontrolled wildcards like `admin:*` or `resource:*`.
4. Constrain **tenant/resource scope** and policy combination; local rules must never override mandatory guardrails.
5. Explicitly specify handling for **INDETERMINATE**, lost audits, clock errors, capability read errors, and unreachable revocation services.
6. Run equivalence tests between active and standby policies within defined semantic bounds.
7. Local copies carry **validity windows or trusted checkpoints**; never run superseded policies indefinitely.

**Never load unverified policies** from an operator-uploaded file into the emergency path. Modifying emergency policies requires SoD, provenance, and baseline testing because changing the policy changes all emergency power.

## 11. When the IdP, PDP, or policy store is unavailable

These three failures are not equivalent:

### 11.1. IdP/SSO outage

When regular users cannot authenticate, **never assume every tokenless request is an emergency request**. Provide an emergency login path with its own pre-provisioned identity/trust anchor controlling device, issuer, challenge, expiry, and granted permissions.

For instance, an out-of-band control plane maintains an emergency operator roster and separately managed hardware-backed credentials. Operators can invoke only specific containment commands; entering the control plane never grants routine customer-data read access.

### 11.2. PDP outage

If the regular PDP goes down while the IdP stays healthy, regular PEPs return authorization unavailable and **do not execute**. The emergency path may evaluate **precompiled/signed emergency policies** verified via local keys/trust anchors for a restricted command set.

Never reuse a normal-flow cached PERMIT as **emergency authorization**, as it may belong to a different tenant, action, policy version, or session. Cached decisions must continue obeying their revocation/freshness semantics.

### 11.3. Policy store or attribute store outage

If ACLs, roles, relationships, or classifications cannot load, normal flows must never assume missing attributes satisfy allow conditions. The emergency path should **minimize dependencies** by supporting only actions independent of those attributes, or relying on pre-issued evidence with explicit scope, validity, and provenance.

**A local snapshot is not always current.** If policy mandates immediate revocation, stale snapshots cannot prove non-revocation when the revocation source is down. You may choose **not to offer sensitive actions** during disconnection, permitting only approved low-blast-radius containment.

### Handling matrix

| Fault | Normal request | Emergency request with valid grant | When emergency sources are also unverifiable |
| --- | --- | --- | --- |
| Primary IdP down | Block unauthenticated execution | Authenticate via independent identity path | Reject |
| Primary PDP down | Fail closed on protected actions | Evaluate via still-valid emergency policy | Reject |
| ACL/role authority down | Never PERMIT with missing attributes | Only actions independent of missing attributes, per policy | Reject |
| Central audit down | Follow durability policy; never silently drop audits | Local durable spool if permitted and conditions met | Block actions requiring durable audit |
| Clock/revocation authority down | Cannot assert grant is unexpired | Operate only under tightly bounded offline validity contract | Reject when validity cannot be proved |

### "No access" can be an intentional availability outcome

Operations such as full data exports, cross-tenant admin grants, or root policy edits are **not needed for immediate recovery** and must remain disallowed in degraded mode. Safety can require pausing those operations while keeping approved minimal containment commands running.

## 12. Offline capabilities and non-negotiable limits

In isolated or disconnected environments, some systems use **pre-issued signed capabilities** that standby PEPs verify locally.

A conceptual capability:

~~~json
{
  "type": "emergency-capability",
  "issuer": "emergency-authority",
  "audience": "emergency-control-plane",
  "subjectId": "operator-7",
  "incidentId": "INC-42",
  "tenantId": "tenant-a",
  "actions": ["emergency:pause-export"],
  "resourceIds": ["export-controller-tenant-a"],
  "policyRevision": "emergency-v7",
  "notBefore": "2026-11-28T09:00:00Z",
  "expiresAt": "2026-11-28T10:00:00Z",
  "capabilityId": "cap-104",
  "assuranceBinding": "verified-operator-session"
}
~~~

This is an **unsigned** payload purely for conceptual learning. Real implementations must use battle-tested token formats/libraries verifying **signature, issuer, audience, key ID/rotation, not-before, expiry, subject binding, tenant, action, resource, incident, and policy version**. Avoid rolling custom signing/cryptography.

### What can and cannot offline verification prove?

**Can prove**, given trusted keys/clocks: the token originated from a trusted issuer, has not expired locally, and its stated scope matches the request.

**Cannot prove on its own**: the operator was not disabled post-issuance; the grant was not revoked at the authority while disconnected; the incident remains active centrally; current resource state/ACLs have not changed.

Consequently, offline tokens fit only when **an unobservable revocation window is accepted in the threat model**, TTLs are genuinely short, actions are tightly scoped, and containment/reconciliation processes exist. For actions requiring immediate revocation without a live revocation channel, **reject**.

### Replay and binding

- A capability granting **emergency:pause-export** does not grant **emergency:resume-export** unless both are listed.
- Capabilities for tenant A must never work in tenant B.
- Bind tokens to sessions/devices where supported; stealing a token alone should not suffice for another holder.
- For **one-time/irreversible** commands, bind `operationId`/nonce and track consumed state in surviving storage.
- For repeatable commands, use idempotency keys and audit every call rather than assuming "single-use tokens."
- Prevent cross-environment replay using **audience** and environment bindings; staging tokens must never work in production.

Without reliable persistent state, you cannot prove a one-time capability was not already consumed across restarts or offline syncs. If strict replay prevention is required, block the action until suitable state is available.

## 13. Auditing when central systems are degraded

Emergency access often needs to function **at the exact moment central logging/auditing is broken**. You cannot solve this by saying "audit later" without guaranteeing where events survive meanwhile.

An event to record:

~~~json
{
  "eventType": "EMERGENCY_ACTION_ATTEMPTED",
  "eventId": "evt-em-9001",
  "incidentId": "INC-42",
  "operationId": "op-pause-export-41",
  "actorId": "operator-7",
  "credentialOrSessionRef": "em-session-21",
  "tenantId": "tenant-a",
  "action": "emergency:pause-export",
  "resourceType": "tenant-export-controller",
  "resourceId": "export-controller-tenant-a",
  "capabilityId": "cap-104",
  "policyVersion": "emergency-v7",
  "decision": "PERMIT",
  "decisionSource": "EMERGENCY_POLICY",
  "occurredAt": "2026-11-28T09:12:00Z",
  "outcome": "REQUEST_ACCEPTED"
}
~~~

To know whether the command actually took effect, also record **EMERGENCY_ACTION_COMMITTED/FAILED** or emit a new outcome event. **PERMIT and REQUEST_ACCEPTED do not prove the pause finished.**

### Local durable spool / transactional outbox

When the central audit sink disconnects:

1. Persist audit events to **local durable append-only storage/outbox** before confirming completion, if policy requires.
2. Use `eventId`/`operationId` for **idempotent** retries.
3. Restrict read/write permissions, prevent tampering/deletion, encrypt sensitive fields, and manage retention.
4. Monitor capacity, latency, and disk failures; never let a full spool silently drop records.
5. Once connectivity returns, **reconcile** audit events into central storage, detecting gaps, duplicates, and out-of-order sequences while matching business outcomes.
6. Store both ingest time and occurrence time; offline clocks may drift and require reconciliation.

~~~mermaid
sequenceDiagram
    participant O as Emergency operator
    participant G as Emergency PEP
    participant S as Durable local spool
    participant T as Recovery target
    participant C as Central audit

    O->>G: Signed scoped emergency request
    G->>G: Verify identity, grant, policy, obligations
    G->>S: Append authorized-operation intent
    S-->>G: Durable acknowledgement
    G->>T: Execute permitted scoped control
    T-->>G: Outcome
    G->>S: Append outcome event
    Note over C: Central collector may be unavailable
    S-->>C: Reconcile events after recovery
~~~

**Atomicity note:** When the target is a separate service, writing local audit then calling the target **is not a shared transaction**. If a crash happens between steps, reconcile actual target state using `operationId`. Never log COMMITTED solely from intent; never conclude an action definitely executed merely because "audit was written."

### What if the spool also fails?

For operations where policy mandates **durable auditing**, if safe persistence fails, the PEP must **block**. For specific life-saving system containment actions, organizations may **pre-approve a narrow exception** with compensating controls (independent witness, secondary recorder, controlled session, post-incident review), but never silently ignore audit failures in a catch block.

### Avoid leaking secrets in emergency audits

Never log raw bearer tokens, emergency passwords, private keys, OTPs, customer report payloads, or secrets. Reference capabilities/sessions instead of raw tokens; enforce cross-tenant read controls on audits and scrub sensitive operational details from broad dashboards.

## 14. Expiration, revocation, and closing emergency access

An emergency grant **must lose validity automatically** rather than waiting for staff to remember to turn it off.

### Controls

- **Hard expiry:** PEP checks `validUntil` on every command; never use sliding TTLs that auto-extend on activity.
- **Incident binding:** closing an incident revokes/disables associated grants earlier than TTL whenever the authority is reachable.
- **Explicit revocation:** revoke capabilities/keys/sessions over surviving channels, using versions/denylists where designed.
- **Rotation:** rotate credentials/passwords/keys after use or suspected compromise per runbook; never invalidate all recovery paths simultaneously before verifying replacements.
- **Least-active duration:** enable only necessary control planes/features and return to closed state immediately upon recovery.
- **Post-incident attestation:** confirm zero lingering active grants, residual sessions/credentials, or widened emergency rules.

### Limitations to understand

If issued tokens are signed and offline PEPs verify them without live state, **instant revocation cannot be enforced without an active status/revocation channel**. Hard expiry bounds blast windows, yet does not eliminate post-revocation windows entirely. Never claim "instant revocation" when the architecture cannot deliver it.

### Revocation mid-execution

Suppose an emergency operator is authorized to roll back a policy, but their grant is revoked after the check and before commit. This is **TOCTOU (time-of-check to time-of-use)** in authorization. High-risk actions require **commit-time authorization/version checks** or protocols with matching consistency. If offline mode cannot verify required revisions/revocations per policy, do not execute that action.

### Post-incident cleanup checklist

~~~text
1. Revoke or verify expiration of all emergency grants.
2. Close active emergency sessions.
3. Rotate exposed/shared credentials and verify backup custody.
4. Verify emergency policies returned to pre-incident state.
5. Reconcile local audits, action outcomes, and alert delivery.
6. Review tenant/resource/action scopes actually exercised.
7. Confirm production authorization paths operate normally.
8. Update runbooks, risk register, tests, and training.
~~~

Each step should be recorded as an operational event. Marking a ticket "incident closed" does not automatically strip privileges from tokens or service accounts.

## 15. Availability engineering: RTO, RPO, and emergency access

Two metrics commonly guide recovery planning:

- **RTO (Recovery Time Objective):** target time to restore service/functionality within defined bounds.
- **RPO (Recovery Point Objective):** acceptable data-loss window upon recovery. For authorization, specify which data: policy revisions, grants, audit events, or resource state.

**Never confuse RPO with revocation propagation lag.** Restoring a 30-minute-old grant backup may meet business data RPO yet resurrect permissions revoked during those 30 minutes. Recovering authorization stores requires **reconciliation/invalidation** of policies, ACLs, revocations, and active sessions.

### Measurable objectives

| Metric | Definition to agree on |
| --- | --- |
| Emergency route availability | Fraction of drills/real incidents where the emergency path worked |
| Time to verified operator access | From activation start until identity/authority checks complete |
| Time to scoped containment | From incident declaration until containment command confirms outcome |
| Emergency action deny rate | Legitimately blocked requests vs. misconfigurations needing triage |
| Grant expiry/revocation lag | Window where a grant remains usable past intended termination |
| Audit durability rate | Share of events durably persisted before required checkpoints |
| Offline audit backlog age | Time from event occurrence until reconciliation into central store |
| Policy/credential readiness | Drilled/verified state of local policies, keys, and rosters |
| Drill success rate | Share of recovery scenarios completed while holding security invariants |

Organizations must define SLOs by action and risk; **no single default TTL or RTO is safe** for every system.

### Availability is more than "calling the endpoint"

An emergency route returning HTTP 200 without actually pausing exports is a failure. A standby path that executes yet lacks actor/audit attribution or touches another tenant is also a failure. Measure **outcome, scope, durability, and authorization** alongside latency/availability.

### Single points of failure

When designing, list components shared with normal flows: DNS, TLS CAs/trust anchors, KMS, networking, clocks, storage, deployment pipelines, operator laptops, and IAM policies. If normal and emergency flows rely on the same failing KMS, emergency access exists "only on the diagram." Conversely, over-isolating parallel stacks adds maintenance burden and policy drift; balance via regular drills and verification.

## 16. TypeScript example: Dedicated emergency PEP failing closed

The code below expresses a **backend contract**, not a production library. It assumes `emergencyIdentity`, `emergencyPolicyStore`, `capabilityVerifier`, and `durableAuditStore` are built and tested against proper trust anchors. Real implementations must enforce concurrency, persistence, transactions, idempotency, and revocation per risk policy.

~~~typescript
type EmergencyPrincipal = {
  operatorId: string;
  emergencySessionId: string;
  assurance: "strong";
};

type EmergencyCommand = {
  action: "emergency:pause-export" |
          "emergency:rollback-policy";
  tenantId: string;
  resourceId: string;
  incidentId: string;
  operationId: string;
};

type EmergencyCapability = {
  capabilityId: string;
  operatorId: string;
  audience: string;
  issuer: string;
  incidentId: string;
  tenantId: string;
  allowedActions: readonly string[];
  allowedResourceIds: readonly string[];
  policyVersion: string;
  notBeforeEpochMs: number;
  expiresAtEpochMs: number;
};

type EmergencyDecision =
  | {
      kind: "PERMIT";
      grantId: string;
      operatorId: string;
      emergencySessionId: string;
      policyVersion: string;
      obligations: readonly string[];
    }
  | { kind: "DENY"; reasonCode: string }
  | { kind: "INDETERMINATE"; reasonCode: string };

async function authorizeEmergencyCommand(
  verifiedRequest: unknown,
  command: EmergencyCommand,
  signedCapability: string
): Promise<EmergencyDecision> {
  // Never use normal PDP errors to elevate regular users
  // into emergency principals.
  let actor: EmergencyPrincipal;
  try {
    actor = await emergencyIdentity.verifyIndependentSession(
      verifiedRequest
    );
  } catch {
    return { kind: "DENY", reasonCode: "EMERGENCY_IDENTITY_INVALID" };
  }

  // Library must verify signature/issuer/audience/key validity.
  const capabilityResult =
    await emergencyCapabilityVerifier.verify(signedCapability);
  if (capabilityResult.status !== "VALID") {
    return { kind: "DENY", reasonCode: "CAPABILITY_INVALID" };
  }
  const grant: EmergencyCapability = capabilityResult.value;

  // Clock used for expiry checks must satisfy clock policy.
  const now = trustedClock.epochMilliseconds();
  if (
    now < grant.notBeforeEpochMs ||
    now >= grant.expiresAtEpochMs ||
    grant.operatorId !== actor.operatorId ||
    grant.audience !== "emergency-control-plane" ||
    grant.tenantId !== command.tenantId ||
    grant.incidentId !== command.incidentId ||
    !grant.allowedActions.includes(command.action) ||
    !grant.allowedResourceIds.includes(command.resourceId)
  ) {
    return { kind: "DENY", reasonCode: "EMERGENCY_SCOPE_MISMATCH" };
  }

  // Never trust tenant/resource from request body as authority.
  const resource = await emergencyTargets.resolveTrustedTarget({
    tenantId: command.tenantId,
    resourceId: command.resourceId,
    action: command.action
  });
  if (!resource || !resource.isInAuthorizedScope(grant)) {
    return { kind: "DENY", reasonCode: "TARGET_NOT_AUTHORIZED" };
  }

  // Locally accept only valid preapproved policies.
  const policy = await emergencyPolicyStore.loadVerified(
    grant.policyVersion
  );
  if (!policy || !policy.isApprovedAndLocallyValid(now)) {
    return {
      kind: "INDETERMINATE",
      reasonCode: "EMERGENCY_POLICY_UNAVAILABLE"
    };
  }

  const validity = await emergencyGrantState.verifyUsability({
    actor, grant, incidentId: command.incidentId, now
  });
  // While offline, verifyUsability can guarantee only what the
  // approved offline spec covers; never pretend to know recent revocations.
  if (validity !== "USABLE") {
    return {
      kind: "INDETERMINATE",
      reasonCode: "EMERGENCY_GRANT_NOT_VERIFIABLE"
    };
  }

  const policyDecision = policy.evaluate({
    actor,
    grant,
    action: command.action,
    resource,
    context: {
      incidentId: command.incidentId,
      emergencySessionId: actor.emergencySessionId
    }
  });
  if (policyDecision.kind !== "PERMIT") {
    return policyDecision;
  }

  // Bind audit identity/grant to verified data;
  // never use an operatorId self-asserted in the command.
  return {
    kind: "PERMIT",
    grantId: grant.capabilityId,
    operatorId: actor.operatorId,
    emergencySessionId: actor.emergencySessionId,
    policyVersion: policyDecision.policyVersion,
    obligations: policyDecision.obligations
  };
}
~~~

### Separated enforcement and auditing

~~~typescript
async function handleEmergencyCommand(
  verifiedRequest: unknown,
  command: EmergencyCommand,
  signedCapability: string
) {
  const decision = await authorizeEmergencyCommand(
    verifiedRequest,
    command,
    signedCapability
  );
  if (decision.kind !== "PERMIT") {
    throw mapToSafeEmergencyError(decision);
  }

  await emergencyObligations.assertForCurrentOperation({
    command,
    required: decision.obligations
  });

  // Durable intent prior to execution if policy mandates.
  await durableEmergencyAudit.recordIntentIdempotently({
    eventType: "EMERGENCY_ACTION_INTENT",
    operationId: command.operationId,
    incidentId: command.incidentId,
    operatorId: decision.operatorId,
    emergencySessionRef: decision.emergencySessionId,
    capabilityId: decision.grantId,
    action: command.action,
    tenantId: command.tenantId,
    resourceId: command.resourceId,
    policyVersion: decision.policyVersion
  });

  // Target service must re-enforce exact resource/action scope
  // and idempotency; never use workload privilege to widen access.
  const outcome = await emergencyControls.executeScoped(
    command,
    decision
  );
  await durableEmergencyAudit.recordOutcomeIdempotently({
    operationId: command.operationId,
    outcome
  });
  return outcome;
}
~~~

**What pseudocode alone does not guarantee:**

1. Identity, grant, and policy checks can occur **before a revocation**; powerful actions require commit-time version/re-check guards.
2. Writing intent before calling the target is not a distributed transaction; crash/retry requires reconciling by `operationId` and idempotency conditions.
3. If `recordOutcome` fails after the target already committed, never blindly replay a non-idempotent mutation. Maintain command/outcome state on the target or use a transaction/outbox where appropriate.
4. `emergencyGrantState.verifyUsability` cannot guarantee immediate revocation while completely offline; offline mode must bound scope, TTL, and action types.
5. **Trusted clock** and clock-skew handling are dependencies themselves; if clock integrity fails for time-bounded grants, deny unverifiable actions.
6. `emergency:rollback-policy` also requires verifying artifact digests, target versions, and rollback safety preconditions; holding a grant alone is insufficient.
7. Command payloads require schema validation; `incidentId`, `tenantId`, and `resourceId` never become authoritative merely by appearing in JSON.
8. Demo code omits cryptographic implementation; use vetted libraries and key protections rather than hand-rolled string-comparison verifiers.

## 17. Relationship among emergency access, RBAC, ABAC, ACLs, and tenants

**RBAC:** The **EmergencyOperator** role merely identifies a pool of people/credentials eligible to enter the workflow. A role never unconditionally grants every action or object.

**ABAC:** Decisions also depend on time, incident state, identity assurance, trusted network/device origin, risk tier, target classification, and grant validity.

**ACL/ownership:** Emergency rights on a resource may differ from routine rights, yet must define explicit **object/resource scope**. An operator permitted to roll back tenant A's policy does not implicitly gain permission to read tenant A's customer records.

**Tenant:** Emergency capabilities must bind exact tenant(s). If platform operators must handle multiple tenants, require scoped cross-tenant rules with matching approvals/audits rather than treating `PlatformAdmin` as an unlimited wildcard.

**Server-side PEP:** Even when the UI exposes emergency buttons only to operators, APIs, CLIs, and workers must verify action + target + capability. Never let a browser directly pass `emergencyMode=true`, `incidentActive=true`, or `approved=true` without verified authority.

### Combining with normal policies

A clear strategy:

~~~text
if request is normal:
  normal authorization policy -> PEP
if request is for a predefined emergency action:
  independent emergency identity + scoped grant
  + emergency policy + mandatory guardrails -> emergency PEP
otherwise:
  DENY
~~~

Never combine via **normal PERMIT OR emergencyMode**. If both policy domains apply to the same action, define explicit precedence and conditions, and test that emergency capabilities never bypass mandatory deny/tenant/data-scope rules.

## 18. Emergency rollback when a policy accidentally locks out the system

A classic availability failure: a newly activated policy contains an overly broad DENY, stripping even regular admins of `policy:publish` to fix it. If recovery relies on that broken policy, the organization locks itself out.

### Minimal rollback architecture

1. **Immutable policy revisions:** published policy sets carry verified revision IDs and digests.
2. **Approved rollback targets:** the emergency channel knows a reviewed set of restorable versions; never accept arbitrary artifacts.
3. **Independent approval authority:** personnel authorized to roll back do not rely on the broken policy to prove their authority.
4. **Target scope:** roll back only the affected service/tenant/environment; never disrupt every tenant for one tenant's bug.
5. **Version check:** compare current active revision against expected revision to prevent concurrent overwrites.
6. **Controlled activation:** verify target PDPs/PEPs load the policy, handle cache invalidation, and track mixed versions.
7. **Durable audit:** log requester/approver, artifact digest, before/after revisions, scope, and actual outcome.

### Pseudocode for a rollback command

~~~text
Emergency request:
  actor = verified emergency operator
  incident = INC-42
  action = emergency:rollback-policy
  policyId = tenant-a/report-access
  expectedActiveRevision = rev-18
  rollbackTargetRevision = rev-17

Authorization:
  verify emergency identity, grant and quorum
  verify approved immutable rollback artifact rev-17
  verify tenant, environment and version guard
  verify durable audit capability

Execution:
  create idempotent publication intent
  CAS active policy binding rev-18 -> rev-17
  trigger signed policy rollout and cache invalidation
  observe PDP/PEP activation outcome
  reconcile audit and revoke emergency grant
~~~

**Rollbacks are not automatically safe just because an older revision once worked.** Older revisions may contain patched vulnerabilities, conflict with new data schemas, or have been superseded for legal reasons. Emergency policies must specify who may select rollback targets, minimum validation rules, and when to halt instead of restoring a dangerous revision.

### Mixed versions during recovery

PDP A may load rev-17 while PDP B still runs rev-18, and PEPs may cache rev-18 decisions. Never declare "recovered" simply because a write to the policy store succeeded. Enforce **version visibility**, invalidation/epochs, and optionally pause risky actions until all required components meet activation criteria.

## 19. Emergency access across service-to-service calls and background workers

Emergency access often involves **a human requesting, a service orchestrating, and a worker executing later**. Here *confused deputy* bugs arise: a service holding broad technical privileges acts beyond the requester's scope.

For example, an operator is permitted `emergency:pause-export` for tenant A, while the control plane holds platform-wide admin credentials and sends a worker this payload:

~~~json
{
  "tenantId": "tenant-a",
  "action": "pause-all-exports",
  "incidentId": "INC-42",
  "operationId": "op-41"
}
~~~

If the worker blindly trusts "messages from the internal queue," a payload altered to tenant B or a broader action violates scope.

### How to bind authority

A **trusted job envelope** requires:

- **initiating operator ID**, workload identity, and emergency grant/capability reference;
- **incident ID, action, resource, and tenant**, verified prior to enqueuing;
- **operation ID/idempotency key**, policy version, and validity bounds;
- **message provenance/integrity** appropriate to the trust boundary;
- **audit reference** linking intent and outcome;
- **execution-time revalidation policy**, especially if the grant expires or is revoked.

Workers must enforce **action authorization at execution time**—via verified delegated capabilities or live checks against emergency authority—while target data services protect resources. **Workload identity proves who the worker is; it never replaces the operator's business privileges.**

### Late jobs arriving after incident closure

A message enqueued while a grant was valid gets processed after expiry. Policy may choose:

1. **Require fresh grant at execution:** abort if the grant expired or was revoked. Fits most sensitive actions.
2. **Irrevocable bounded command intent:** allow a validly committed/recorded intent to finish post-expiry only under an explicitly approved protocol, scope, and idempotency contract.

Never default to option two simply because the message sat in an internal queue. Specify and test the exact semantics; absent a specification, **fail closed** when evidence is missing.

## 20. Monitoring, alerting, and detecting emergency path abuse

Because emergency paths are rarely exercised, every activation carries high diagnostic value. Alerts, however, require recipients and response procedures; logging alone is insufficient.

### Event lifecycle

~~~text
EMERGENCY_ACCESS_REQUESTED
  -> EMERGENCY_IDENTITY_VERIFIED
  -> EMERGENCY_ACCESS_APPROVED / REJECTED
  -> EMERGENCY_GRANT_ACTIVATED
  -> EMERGENCY_ACTION_ATTEMPTED
  -> EMERGENCY_ACTION_COMMITTED / FAILED / BLOCKED
  -> EMERGENCY_GRANT_REVOKED / EXPIRED
  -> EMERGENCY_AUDIT_RECONCILED
  -> EMERGENCY_POST_INCIDENT_REVIEWED
~~~

Not every system needs these exact event names; what matters is **tracing end-to-end from privilege request through final outcome and revocation**.

### Signals worth watching

| Signal | Risk or investigative action |
| --- | --- |
| Emergency activated outside valid incident | Possible abuse or workflow bug |
| Operator absent from emergency roster | Identity spoofing or stale roster data |
| Spike in denied requests | Credential probing, misconfiguration, or scope-bypass attempts |
| Out-of-grant action/resource/tenant | Cross-tenant or privilege escalation attempt |
| COMMITTED event after grant expiration | TTL/revocation/enforcement regression |
| Emergency sessions surviving incident closure | Cleanup failure |
| Central audit missing local spool events | Evidence loss or ingestion failure |
| Policy revision mismatch between PEP and control plane | Policy drift / mixed rollout |
| Same capability used from unusual devices/regions | Token theft / replay risk |
| Surge in emergency usage | Prolonged dependency outage or emergency path used as routine |

Route **direct alerts to security/on-call** upon grant activation, high-risk action execution, and incomplete audit reconciliation, credential rotation, or grant revocation. Restrict access to sensitive event details; never put raw secrets into metric labels.

### Separating attempted, authorized, and executed

A DENIED action must be logged as denied with zero COMMITTED outcomes. A PERMITted action whose target times out may remain `UNKNOWN_OUTCOME` until reconciled. Investigations cannot rely solely on HTTP 200/500 because requests can fail post-commit; track `operationId` and actual target state.

## 21. Game days and emergency access drills

**An undrilled emergency route does not have verified availability.** Accounts/keys expire, rosters drift, laptops lack out-of-band network access, trust anchors go out of sync, or local policies go stale.

### Drill scenarios

| Scenario | What must be proved |
| --- | --- |
| SSO/IdP outage | Operators authenticate via standby channel while regular users get zero bypass |
| PDP outage | Normal APIs fail closed while scoped emergency actions execute |
| Central audit sink outage | Local durable spool works and reconciles upon recovery |
| Vault unavailable | Designed standby custody works, or runbooks state exact limits |
| One custodian unreachable | Valid alternate/quorum exists without silently dropping SoD |
| Suspected compromised emergency credential | Revoked, rotated, and switched to verified standby |
| Tenant A incident | Zero impact on tenant B |
| Policy rollback | Exact artifact digest, version CAS, PEP/PDP activation, and cache update |
| Expired/revoked grant | Action blocked even while UI/session stays open |
| Worker handles delayed job | Refuses expired scopes/grants per policy |
| Skewed offline clock | Rejects grants when validity cannot be trusted |
| Audit spool full | Never silently drops audits; obeys durability policy |

### Organizing a drill

1. **Pick a sandbox or tightly scoped production-safe target** with flags and approvals protecting real customer data.
2. Prepare a synthetic incident, synthetic target resources, and staff playing operator, approver, auditor, and observer.
3. Inject dependency failures only at permitted test boundaries; never shut down company-wide production IdPs "for a quick test."
4. Measure time to verify operator, issue grant, execute action, revoke, reconcile audits, and restore normal paths.
5. Exercise **negative paths** such as wrong tenant, expired capability, wrong audience, missing quorum, and failed audit.
6. Record evidence, gaps, and remediation owners; update runbooks and regression tests.
7. Re-test whenever IdPs, PDPs, trust anchors, policies, or runbooks change.

### Success criteria

A drill passes only when **right actor**, **right scoped action**, **right target**, **verified authority**, **complete auditing**, **zero openings for routine traffic**, and **clean grant closure** all hold. Merely opening the console is not enough.

## 22. Security and availability test matrix

Testing should span policy unit tests, integration tests between emergency PEP and target services, failure injection, and process drills. Use **dedicated test tenants** and non-destructive actions; for mutations, assert before/after state.

| Test ID | Scenario | Expected outcome |
| --- | --- | --- |
| EA-001 | Normal user calls emergency endpoint during PDP outage | DENY; zero privilege escalation |
| EA-002 | User passes `emergencyMode=true` in body | Does not grant emergency access |
| EA-003 | Unauthenticated emergency operator | DENY; zero execution |
| EA-004 | Valid credential lacking emergency grant | DENY |
| EA-005 | Capability with wrong signature/issuer/audience | DENY |
| EA-006 | Capability used before `notBefore` or after `expiresAt` | DENY |
| EA-007 | Tenant A capability targeting tenant B | DENY; zero side effects |
| EA-008 | `pause-export` capability calling `download-all` | DENY |
| EA-009 | Resource ID outside grant | DENY |
| EA-010 | Client-forged incident ID | Insufficient to activate |
| EA-011 | Missing independent approval when policy requires | DENY / grant not issued |
| EA-012 | Same approver retries multiple times | Never double-counts toward quorum |
| EA-013 | Signed staging capability sent to production | DENY |
| EA-014 | Invalid local emergency policy digest/expiry | Fail closed |
| EA-015 | Normal PDP unavailable | Normal actions blocked; only preapproved emergency actions work |
| EA-016 | Normal IdP unavailable | No anonymous normal requests; independent channel works |
| EA-017 | Attribute authority current revision unknown | Never PERMIT actions needing strong freshness |
| EA-018 | Offline capability after revocation | Matches offline risk contract; never claims instant revocation |
| EA-019 | Grant expires while session stays open | New commands blocked |
| EA-020 | Grant revoked right before commit | Commit-time consistency enforced per policy |
| EA-021 | Audit spool has capacity | Durable persistence, exact `eventId` reconciliation |
| EA-022 | Audit spool full/failing | Blocks mandatory-audit actions; never silently drops |
| EA-023 | Execution succeeds, audit outcome retries | Never re-executes mutation without reconciliation |
| EA-024 | Worker receives wrong tenant/grant job | Blocked at worker PEP |
| EA-025 | Worker receives job post-expiry | Aborts when policy mandates fresh grant |
| EA-026 | Policy rollback digest mismatches approved artifact | Does not activate |
| EA-027 | Two concurrent rollbacks | Version CAS/idempotency prevents uncontrolled overwrite |
| EA-028 | Mixed PDP/PEP versions post-rollback | Not declared complete until activation criteria pass |
| EA-029 | Restoring normal access | Emergency grants revoked/expired, normal PDP re-enforces |
| EA-030 | Emergency operator attempts reading customer data | DENY if scope covers containment only |
| EA-031 | Support uses emergency role across tenants | Restricted to granted tenant actions/resources; no wildcards |
| EA-032 | Stale cached Permit after incident | Old grants unusable past validity |
| EA-033 | Local audit missing actor/operator | Test fails due to incomplete accountability |
| EA-034 | Key rotation and old credential rights | Old tokens handled per key validity/revocation policy |

### Prioritizing test tiers

**Every PR touching authorization:** default deny, identity+tenant binding, invalid capability, action/resource scope, grant expiry, and mandatory auditing.

**Before high-risk releases:** IdP/PDP outage integration, revocation races, async workers, rollback CAS, key rotation, and spool failures.

**Scheduled / game days:** zone loss, multi-region version skew, custodian unavailability, offline clocks/revocation, audit reconciliation, and post-incident reviews.

Never skip negative tests because "emergencies rarely happen." Rarely executed code paths accumulate silent bugs as dependencies and policies evolve.

## 23. TypeScript example: Integration tests for emergency access

Examples use Jest/Vitest style with **hypothetical fixtures** simulating normal IdP/PDP unavailability, operators/grants/tenants, sandbox control-plane targets, and audit inspection. Never run test endpoints capable of triggering emergencies in real production.

### 23.1. PDP outage does not elevate regular users

~~~typescript
describe("emergency authorization isolation", () => {
  beforeEach(async () => {
    await fixture.resetEmergencyTestEnvironment();
    await fixture.createTenant("tenant-a");
    await fixture.createTenant("tenant-b");
    await fixture.createUser("bob", "tenant-a", ["Viewer"]);
    await fixture.createEmergencyTarget({
      id: "export-controller-tenant-a",
      tenantId: "tenant-a",
      state: "RUNNING"
    });
  });

  it("does not make normal PDP outage a global permit", async () => {
    await fixture.normalPdp.setAvailability("DOWN");
    const before = await fixture.exportControllerState("tenant-a");

    const normal = await api.as("bob").post(
      "/tenants/tenant-a/exports/pause",
      { emergencyMode: true }
    );

    expect(normal.status).toBeGreaterThanOrEqual(400);
    expect(await fixture.exportControllerState("tenant-a"))
      .toEqual(before);

    const emergency = await emergencyApi.asNormalUser("bob").post(
      "/emergency/pause-export",
      { tenantId: "tenant-a", incidentId: "INC-42" }
    );
    expect([401, 403]).toContain(emergency.status);
    expect(await fixture.exportControllerState("tenant-a"))
      .toEqual(before);
  });
});
~~~

The test verifies **two entry points**: normal routes must not fail open on PDP failure, and emergency routes must reject regular users self-asserting incident/`emergencyMode`.

### 23.2. Wrong tenant/action capability leaves state unchanged

~~~typescript
it("restricts emergency capability to exact tenant and action", async () => {
  await fixture.prepareVerifiedEmergencyOperator("operator-7");
  await fixture.issueTestEmergencyCapability({
    operatorId: "operator-7",
    incidentId: "INC-42",
    tenantId: "tenant-a",
    actions: ["emergency:pause-export"],
    resourceIds: ["export-controller-tenant-a"],
    expiresInSeconds: 600
  });

  const beforeB = await fixture.exportControllerState("tenant-b");
  const crossTenant = await emergencyApi.as("operator-7").post(
    "/emergency/pause-export",
    {
      incidentId: "INC-42",
      tenantId: "tenant-b",
      resourceId: "export-controller-tenant-b"
    }
  );

  expect([403, 404]).toContain(crossTenant.status);
  expect(await fixture.exportControllerState("tenant-b"))
    .toEqual(beforeB);

  const forbiddenAction = await emergencyApi.as("operator-7").post(
    "/emergency/download-all-data",
    { tenantId: "tenant-a", incidentId: "INC-42" }
  );
  expect([403, 404]).toContain(forbiddenAction.status);
  expect(await fixture.customerFilesProduced("tenant-a")).toBe(0);
});
~~~

Never treat an endpoint as authorized merely because **some valid capability** was presented; the PEP must check **audience, subject, action, tenant, resource, and validity**.

### 23.3. Expired grant despite open session

~~~typescript
it("rejects commands after the hard expiry", async () => {
  await fixture.useControllableTrustedClock("2026-11-28T09:00:00Z");
  await fixture.prepareVerifiedEmergencyOperator("operator-7");
  await fixture.issueTestEmergencyCapability({
    operatorId: "operator-7",
    incidentId: "INC-42",
    tenantId: "tenant-a",
    actions: ["emergency:pause-export"],
    resourceIds: ["export-controller-tenant-a"],
    expiresInSeconds: 120
  });

  await fixture.advanceTrustedClockBySeconds(121);
  const before = await fixture.exportControllerState("tenant-a");
  const response = await emergencyApi.as("operator-7").post(
    "/emergency/pause-export",
    {
      tenantId: "tenant-a",
      resourceId: "export-controller-tenant-a",
      incidentId: "INC-42"
    }
  );

  expect([403, 401]).toContain(response.status);
  expect(await fixture.exportControllerState("tenant-a"))
    .toEqual(before);
});
~~~

Use a **controllable clock** in tests rather than sleeping 121 seconds. Also test clock skew/boundary expiry (`now == expiresAt`), key rotation, and valid sessions paired with revoked grants.

### 23.4. Audit sink failure: never silently drop evidence

~~~typescript
it("blocks a mandatory-audit action when durable spool fails", async () => {
  await fixture.prepareScopedEmergencyGrant({
    operatorId: "operator-7",
    tenantId: "tenant-a",
    action: "emergency:rollback-policy",
    incidentId: "INC-42"
  });
  await fixture.localAuditSpool.simulateDiskFull();

  const before = await fixture.activePolicyRevision("tenant-a");
  const response = await emergencyApi.as("operator-7").post(
    "/emergency/rollback-policy",
    {
      tenantId: "tenant-a",
      policyId: "report-access",
      targetRevision: "rev-17",
      incidentId: "INC-42"
    }
  );

  expect(response.status).toBeGreaterThanOrEqual(400);
  expect(await fixture.activePolicyRevision("tenant-a"))
    .toEqual(before);
});
~~~

If policy approves a specific containment exception when the audit spool fails, write a dedicated test for that **exact exception and compensating control**—never turn audit errors into default Permit.

### 23.5. Reconciling audits and preventing duplicate execution

~~~typescript
it("reconciles a repeated outcome without reexecuting the command", async () => {
  await fixture.prepareScopedEmergencyGrant({
    operatorId: "operator-7",
    tenantId: "tenant-a",
    action: "emergency:pause-export",
    incidentId: "INC-42"
  });
  await fixture.centralAudit.setAvailability("DOWN");

  const operationId = "op-41";
  const first = await emergencyApi.as("operator-7").post(
    "/emergency/pause-export",
    {
      operationId,
      tenantId: "tenant-a",
      resourceId: "export-controller-tenant-a",
      incidentId: "INC-42"
    }
  );
  expect(first.status).toBe(200);
  expect(await fixture.localSpool.hasOperation(operationId))
    .toBe(true);

  // Simulate retry with identical operationId and payload.
  await emergencyApi.as("operator-7").post(
    "/emergency/pause-export",
    {
      operationId,
      tenantId: "tenant-a",
      resourceId: "export-controller-tenant-a",
      incidentId: "INC-42"
    }
  );
  expect(await fixture.targetExecutionCount(operationId)).toBe(1);

  await fixture.centralAudit.setAvailability("UP");
  await fixture.reconcileEmergencyAudit();
  expect(await fixture.centralAudit.countOperation(operationId)).toBe(1);
});
~~~

Tests must distinguish **target action idempotency** from **audit ingestion deduplication**: verify both. If an operation cannot be made idempotent, the protocol must query actual outcome before retrying rather than resending blindly.

### 23.6. Testing policy rollback with digests and versions

~~~typescript
it("does not rollback to an artifact that was not preapproved", async () => {
  await fixture.prepareScopedEmergencyGrant({
    operatorId: "operator-7",
    tenantId: "tenant-a",
    action: "emergency:rollback-policy",
    incidentId: "INC-42"
  });
  await fixture.setActivePolicy("tenant-a", "rev-18");
  const before = await fixture.activePolicyRevision("tenant-a");

  const response = await emergencyApi.as("operator-7").post(
    "/emergency/rollback-policy",
    {
      tenantId: "tenant-a",
      policyId: "report-access",
      targetRevision: "unapproved-rev",
      incidentId: "INC-42"
    }
  );

  expect([403, 409, 422]).toContain(response.status);
  expect(await fixture.activePolicyRevision("tenant-a"))
    .toEqual(before);
});
~~~

These tests are **illustrative code**. In real systems, use dedicated fixtures, fake credentials, actor scopes, and real concurrency; lock down HTTP status assertions to the API contract. Never run rollback/containment tests against production data without safety safeguards.

## 24. Scenario exercise: Midnight authorization incident

A company operates a multi-tenant SaaS platform. At 01:20, on-call discovers an export queue generating anomalous files while primary SSO logins fail. The regular PDP is also unstable. The system has an isolated emergency control plane with two actions:

~~~text
emergency:pause-export
emergency:rollback-policy
~~~

Actors and conditions:

| Component | Status |
| --- | --- |
| Alice | On-call operator, on the emergency roster |
| Bob | Independent security reviewer, online |
| Carol | Tenant Admin A, not on the emergency roster |
| Dave | Platform support, delegation expired yesterday |
| Tenant A | Experiencing anomalous exports |
| Tenant B | Operating normally |
| Emergency policy | v7, signed and pre-provisioned in the control plane |
| Emergency credential | Authenticates via a mechanism separate from normal SSO |
| Central audit | Temporarily unable to ingest |
| Local spool | Has capacity, durability verified |
| Grants | Tenant/action scoped, 30-minute hard TTL, no auto-renewal |

### Questions

1. Can Alice use the failing normal login as grounds to ask the API for PERMIT?
2. With primary SSO down, what evidence is needed to authenticate Alice at the emergency plane?
3. Alice receives **emergency:pause-export for tenant A**. May she pause tenant B?
4. Carol holds the Tenant Admin A role; can she activate the emergency route herself?
5. Bob approves Alice, but Alice alters the payload to **rollback-policy**. Does the prior approval remain valid?
6. Central audit is down while the local spool works. May `pause-export` execute?
7. The local spool also fills up right before a rollback command whose policy mandates durable audit. May it proceed?
8. A `pause-export` command succeeds, but the response drops and the operator retries. What consequence must be prevented?
9. After 30 minutes, the grant expires while the browser remains open. May Alice keep issuing commands?
10. The normal PDP recovers, yet some APIs still serve cached PERMITs from before the outage. What must be verified?
11. Policy rev-18 just caused an outage. Why cannot just any older policy revision be rolled back to?
12. A worker picks up a pause job after the incident has closed. When may it still execute?
13. If Alice loses emergency eligibility while the control plane is offline, can instant revocation be guaranteed?
14. What evidence is required to declare the incident resolved and emergency access closed?

### Answers and explanations

**1.** No. Normal IdP/PDP failures never create authorization. Normal requests must fail closed when authority cannot be established.

**2.** A pre-provisioned independent authentication mechanism: operator identity, hardware/device credential or approved custody process, trusted authority, and session binding. "I am on call" alone is never accepted.

**3.** No. The grant binds tenant A, a specific action, and a specific resource; tenant B must remain isolated.

**4.** Not without a valid emergency identity/grant. Being Tenant Admin A does not make someone an emergency operator.

**5.** No. Approvals/capabilities bind action, target, incident, policy version, and operation semantics; changing the payload requires re-review.

**6.** Yes, **if policy approves durable local spooling as temporary evidence** and identity, scope, TTL, and obligations pass; must reconcile once central audit recovers.

**7.** No for actions requiring durable audit. Never silently skip audits because of an emergency; any exception must be pre-approved with real compensating controls.

**8.** Use `operationId`/idempotency and outcome verification; never re-execute mutations or emit duplicate logical audit events on retry.

**9.** No. Every command verifies hard expiry; an open browser session never extends grant validity.

**10.** Check policy/ACL versions, cache invalidation, revocation SLAs, scope, and fail-closed behavior on dependency errors; recovery never validates stale caches.

**11.** Older revisions may harbor vulnerabilities or break newer data contracts; roll back only to verified targets binding digest, base revision, and proper approval.

**12.** Per execution-time authorization policy: usually requires a still-valid grant or an explicitly committed, irrevocable intent under a documented protocol. Never run merely because a message arrived from an internal queue.

**13.** No if offline PEPs verify only signed capabilities without live revocation feeds. Bound TTL/scope and block actions demanding immediate revocation.

**14.** Containment outcomes, before/after policy/PEP versions, reconciled intent/outcome audits, actors/quorum, revoked/expired grants, closed sessions, rotated credentials where needed, and post-incident review.

### Extension exercise

Propose **at least three emergency actions** tailored to your own product. For each action, write out:

~~~text
Action:
Business/security objective:
Actor and identity path:
Required approval:
Tenant/resource scope:
Grant TTL and revoke semantics:
Offline dependencies:
Audit durability requirement:
Compensation when a dependency is down:
Negative integration tests:
Cleanup and post-incident owner:
~~~

If you cannot specify an action **narrowly enough to test and audit**, redesign it instead of creating an "omnipotent emergency admin."

## 25. Anti-patterns in emergency access implementations

### 25.1. Fail-open on authorization service timeout

Code catches PDP errors and returns PERMIT for everyone. This is an **authorization bypass**, not emergency access. Fix by failing closed in the normal PEP and building an **independent emergency PEP** for pre-approved actions.

### 25.2. Request-supplied `emergencyMode` boolean

APIs let clients send `emergencyMode=true` or `role=EmergencyAdmin` to bypass guards. A body field proves neither an incident nor authority. Fix with verified emergency identities, signed/scoped grants, and policies.

### 25.3. An uncontrolled shared root account

Every operator uses the same password with no attribution or rotation. Whenever shared credentials are unavoidable, enforce custody logs, individual operator attestation, session recording, restricted privileges, and post-use rotation.

### 25.4. Standby path depending 100% on the broken IdP

The emergency portal redirects to the very SSO currently experiencing an outage. Emergency access exists on paper but has zero real availability. Fix via dependency mapping and drilling independent authentication paths.

### 25.5. A single operator holding all keys

If that person is unreachable or loses their device, the mechanism fails. Fix with rosters, backup custodians/quorums, protected recovery flows, and never sharing passwords in insecure chats.

### 25.6. System-wide permission wildcards

Granting `emergency:*` on `resource:*` across all tenants turns one compromised credential into a multi-tenant catastrophe. Fix with narrow action vocabularies and strict resource, tenant, environment, and hard-expiry bounds.

### 25.7. Emergency roles lingering after incidents

Privileges get added to regular accounts and never removed. Fix with grant TTLs, incident binding, auto-expiry, isolated sessions, and evidence-backed cleanup.

### 25.8. "Audited" only in memory

Services enqueue logs asynchronously without durability and crash. Fix with local durable spools/outboxes, event IDs, retries, reconciliation, and blocking mandatory-audit actions when persistence fails.

### 25.9. Treating audit intent as outcome

Logging `EMERGENCY_ACTION_COMMITTED` before the target service finishes. Fix by separating intent and outcome events, enforcing idempotency, and verifying target state.

### 25.10. Assuming offline signed tokens revoke immediately

PEPs check signatures/expiry offline with zero revocation connectivity. Revoked grants stay usable until expiration. Fix by documenting offline risk windows, keeping TTLs short, or excluding actions needing immediate revocation.

### 25.11. Reusing cached normal Permits in emergency routes

Pre-incident user/tenant/action cache entries get reused because the PDP failed. Fix with separate policy domains/keys, strict subject/action/resource/tenant binding, and freshness checks; emergency access is never a Permit fallback.

### 25.12. Workers exercising their DB privileges as operator privileges

An API permits pausing tenant A exports, yet the worker pauses every tenant. Fix with verified job envelopes, exact target scoping, and worker/target-level re-enforcement.

### 25.13. Arbitrary rollbacks to old revisions

Previously deployed policies may harbor vulnerabilities or schema incompatibilities. Fix with approved rollback targets/digests, version CAS, validation, and rollout monitoring.

### 25.14. Failing to identify the real actor behind shared accounts

Audits show `service=root` without which operator checked out the credential. Fix with custody logs and session binding rather than masking identities behind shared names.

### 25.15. Drilling only the happy path

An operator clicks one sandbox button and gets HTTP 200 without testing TTLs, audits, tenants, IdP outages, or revocations. Fix with controlled failure injection, negative tests, and outcome verification.

### 25.16. Emergency access becoming routine workflow

Engineers invoke break-glass to skip JIT approvals because it is "faster." Fix by alerting on every activation, binding incidents, analyzing usage anomalies, and streamlining legitimate routine privileged workflows.

### 25.17. Opening debug holes without closing them

During incidents, teams add firewall exceptions, temporary credentials, debug endpoints, or broad IP allowlists and forget to remove them. Fix with change records, explicit expirations, cleanup tests, drift detection, and post-incident reviews.

### 25.18. Equating control-plane 200 with incident success

Grants issue and endpoints return 200 while the target keeps running anomalous exports. Fix with target **outcome monitoring**, alerts, and verification that normal state can resume.

## 26. Phased runbook template

Write runbooks **before incidents**, review and version them, store them somewhere reachable during normal system outages, and drill regularly. Never embed passwords, private keys, or full recovery secrets in widely accessible docs; document only where/how authorized personnel obtain them.

### Phase A — Prepare (PREPARE)

| Item | Reference owners / teams | Evidence |
| --- | --- | --- |
| Define emergency action catalog | Security + Service owners | Action catalog with threat model |
| Define tenant/resource scopes | Product/security owners | Policies and test cases |
| Provision emergency identities | IAM/security operations | Identity readiness / drill record |
| Prepare capabilities/custody | Security operations | Key inventory, quorum, rotation record |
| Approve emergency policies | Authorized policy approvers | Digest/version, signed artifact |
| Prepare durable auditing | Platform/observability | Spool health and reconciliation tests |
| Prepare recovery/rollback targets | Platform release owners | Approved immutable revisions |
| Maintain on-call & backup rosters | Incident management | Active verified roster |
| Drill failure modes | SRE + Security | Drill results and residual risks |

**Preparation succeeds** not when "a backup account exists," but when the account authenticates while the IdP is down, holds only needed rights, produces durable audits, and negative tests block out-of-scope actors.

### Phase B — Activate (ACTIVATE)

1. Confirm the incident qualifies for emergency access and create an incident ID.
2. Designate incident commander, operator, approvers/custodians, and observer as required.
3. State an explicit goal: e.g., "pause exports in tenant A," never "get full system access."
4. Authenticate the operator over the independent path, checking device and authority.
5. Verify quorum/SoD; if invoking an exception path, record rationale and compensating controls.
6. Issue a grant with finite scope/TTL; **never paste secrets into public tickets or chats**.
7. Confirm notifications reached security/on-call and the local audit/spool is ready.

If identity/quorum/grant verification fails, never skip it due to urgency. Switch to another **preapproved** standby path or halt the action until conditions are met.

### Phase C — Execute (EXECUTE)

1. Operator submits only actions/resources/tenants allowed by the grant.
2. Emergency PEP verifies grant, trust, target, TTL, and policy on every command.
3. Persist durable intent using `operationId`/idempotency for mutating actions.
4. Target service/worker re-verifies authorization scope and executes the exact command.
5. Record outcome and verify actual target state from authoritative sources.
6. Monitor for out-of-scope calls, token replays, policy mismatches, or audit backlogs.
7. If extensions are required, issue a new grant or run approved renewal steps; **never auto-extend TTLs just because a session stays open**.

### Phase D — Recover and close (RECOVER)

1. Confirm normal systems recovered: IdP/PDP/attribute sources and policy versions.
2. Revoke/expire emergency grants; close sessions and cancel/purge invalid queued jobs.
3. Reconcile credential inventory and rotate secrets as needed.
4. Verify targets/tenants are not left in unintended emergency configurations.
5. Reconcile local audits; verify event counts, IDs, outcomes, and offline windows.
6. Review permissions, policy/ACL/cache revocations, and post-recovery multi-region state.
7. Complete independent post-incident review; update risk register, tests, and runbooks.

### Shift handoff evidence template

~~~text
Incident ID:
Emergency operator(s) and authenticating authority:
Independent approver(s) / exception rationale:
Emergency capability IDs and validity windows:
Permitted actions, tenant/resource scope:
Executed operation IDs and observed outcomes:
Policy/artifact version before/after:
Audit durability/reconciliation status:
Credential rotation and grant revocation evidence:
Known gaps/residual risks and owners:
Post-incident review reference:
~~~

Handoff records contain access-controlled metadata/evidence; never insert raw secrets or customer data.

## 27. Emergency access design and operations checklist

- [ ] Separate emergency access from routine admin privileges, JIT elevation, and fail-open bugs.
- [ ] Define concrete emergency use cases granting only necessary containment/recovery actions.
- [ ] Document assets, threat models, trust boundaries, offline dependencies, and residual risks.
- [ ] Pre-provision an emergency identity path **not completely coupled to the primary IdP that may fail**.
- [ ] Ensure operators use accountable identities/credentials with threat-model-appropriate authentication strength.
- [ ] Define custodians, approvers, alternates, and SoD/quorum even under partial component degradation.
- [ ] Never accept client-supplied `emergencyMode=true` as authorization proof.
- [ ] Bind every grant to subject, action, tenant, resource, incident, environment, and hard expiry.
- [ ] Emergency policies are reviewed, provenance-verified revisions/artifacts defaulting to DENY.
- [ ] Mandatory tenant isolation, object-level scopes, and baseline guardrails cannot be overridden by arbitrary Permits.
- [ ] Never automatically reuse cached normal PERMITs to ride out authorization outages.
- [ ] Server-side PEPs verify grants and scopes per command; workers, CLIs, and target services still enforce.
- [ ] Policy/attribute/clock/revocation authority losses obey an explicit offline risk contract without false freshness claims.
- [ ] Actions whose permissions, targets, or obligations cannot be verified never execute.
- [ ] Step-up, approvals, or compensating controls are modified only via pre-approved policies.
- [ ] Maintain local durable audits/outboxes where needed, protecting integrity/confidentiality and reconciling post-recovery.
- [ ] Audits reflect real actors, action/tenant/resource, decision source, policy version, intent, and outcome.
- [ ] When mandatory audit durability fails, block actions absent a specifically designed exception.
- [ ] Define retries/idempotency/`operationId` and outcome reconciliation when responses drop.
- [ ] Grants auto-expire, revocations/cleanups are verified, and credentials rotate post-use as required.
- [ ] Policy rollbacks use only approved immutable artifacts, matching targets, and version CAS.
- [ ] Immediate alerts fire on emergency grant activation, risky actions, scope mismatches, and audit backlogs.
- [ ] Test IdP/PDP outages, wrong tenant/action, expired/replayed capabilities, audit failures, stale caches, and async workers.
- [ ] Drill at least one scenario where normal dependencies are genuinely unavailable in a safe environment.
- [ ] Measure RTO/SLOs, time to containment, grant expiry, audit reconciliation, and security outcomes.
- [ ] Post-incident, independently verify actions stayed in scope, all grants were revoked, and runbooks are updated.

**Key takeaway:** **Emergency access** is a **controlled standby authorization path**, not permission to "allow everyone when login fails." To safeguard both **availability** and **RBAC, ABAC, object-level, and tenant boundaries**, systems need **independent emergency identities, narrowly scoped hard-expiring capabilities, server-side PEPs, approved policies, durable audits, revocation/post-incident review workflows, and regular drills**. Whenever permissions for a protected action cannot be proved, **fail closed** remains the safe choice, while resilience comes from a pre-engineered emergency path rather than an improvised bypass.
