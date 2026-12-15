# Emergency Duration in IAM: Bounding Emergency Access Privileges on Time with Verified Revocation

**Emergency access duration** (*time-bound emergency privilege*) is **the policy-permitted timeframe for using a special access privilege to handle an incident**. This privilege may be granted or activated via **Emergency Access / Break-glass / Just-in-Time (JIT)** mechanisms when normal administrative paths cannot meet recovery needs. It must define a **start timestamp, end timestamp, early termination conditions, extension rules, accountable owner, and revocation evidence**. Expiration recorded on a ticket **does not automatically mean** expiration in the target application, session, token, credential, or privileged account.

For example, an engineer is activated for `service:restart` on `cluster-vn-2` to recover a production service for 45 minutes. At minute 45, PAM may mark the request **EXPIRED**, yet an SSH session remains open, an OAuth access token remains valid, or a local administrator account still accepts logins. If those access paths still allow restarting after the deadline, **the time limit exists only on paper**. The workflow must enforce execution limits at the target and verify when privileges are actually blocked.

This lesson belongs to the **Emergency access** chapter of the **Identity and Access Management (IAM) — Identity Lifecycle** module. Its context spans identity lifecycle management following **Joiner–Mover–Leaver (JML)**, integrating **HRIS, IdP/SSO, SCIM, RBAC/ABAC, Privileged Access Management (PAM), service/workload identities, auditing, and reconciliation**. Learners will learn to model emergency duration windows, maintain recovery capability even during IdP/PAM failures, and block **residual privileges** post-emergency.

> **Key message:** Emergency privileges must be **available during valid incidents** yet **never turn into uncontrolled standing administrative privileges**. Design must distinguish **permitted duration**, **credential/session validity lifetime**, and **when the target actually denies operations**.

## 1. Emergency Access and the Meaning of Duration

**Emergency access** is a governed access path for handling critical situations when normal access processes are too slow, unavailable, or lack sufficient privileges to restore service. Examples:
- IdP/SSO cannot sign users in, requiring operations to use an independent recovery path.
- PAM/gateway fails while a control plane needs restoration.
- A production incident requires privileged operations beyond routine roles.
- An IAM configuration lockout prevents normal administrators from repairing policies.
- A data system fails, requiring a pre-prepared, controlled recovery capability.

**Break-glass** typically refers to **a fallback path usable when normal controls fail**. **JIT privileged access** typically refers to **short-term privilege activation upon request and condition checks**. They can work together, yet **are not identical**:
- A JIT flow dependent on IdP/PAM may be **unusable** when that very IdP/PAM is in an outage.
- A break-glass account may be **pre-provisioned** to ensure recovery; if its credential lacks automatic expiry, **usage duration must still be controlled via activation, custody, sessions, monitoring, and post-use recovery** across operational layers.
- An emergency privilege allowed for 30 minutes may need to **end earlier** if the incident resolves or the owner withdraws approval.

### 1.1. Why Not Grant Indefinite Emergency Admin?

If an account perpetually holds high privileges and its credentials can be used freely:
1. Anyone knowing the credential can access **outside emergency shifts**.
2. After the incident ends, privileges **do not automatically shrink**.
3. Operations may gradually rely on the emergency path instead of standard JIT.
4. Accountability blurs when the account is shared.
5. A Mover/Leaver employee may still know the credential or hold stale sessions.
6. Periodic reviews may overlook a rarely used access path.

**Duration** is one risk-reduction layer. It **does not replace** MFA, credential protection, least privilege, SoD, logging, or target authorization.

### 1.2. Not All Emergency Privileges Are Alike

| Case | Access Path | What Needs Time-Bounding |
| --- | --- | --- |
| Restart a service during incident | PAM/JIT scoped role | Grant, session, action, and ticket. |
| Repair IdP policy while IdP offline | Break-glass recovery account | Credential retrieval/use, session, recovery tasks, and post-review. |
| Recover cloud control plane | Emergency admin role | Activation/role assignment, API tokens, resource scope. |
| Access database for recovery | Privileged DB credential | Checkout, DB session, secret rotation, and data modification rights. |
| Run recovery workload | Workload identity/certificate | Workload lease, audience/scope, credential validity, and job lifecycle. |
| Emergency handover after Mover | Temporary delegated role | Assignment, expiry, JML revalidation. |

No single duration number applies to every organization. Duration must reflect **impact level, revocability, recovery plan, subject, and resource sensitivity**.

## 2. Distinguishing Six Kinds of "Clocks" in Emergency Access

An emergency privilege may carry multiple simultaneous limits that do not synchronize automatically.

| Limit Type | Question | Example |
| --- | --- | --- |
| **Request/approval validity** | Until when can the activation approval still be used to start? | Approval valid only to begin within 15 minutes. |
| **Emergency business window** | Until when is the incident/ticket valid and required work allowed? | Incident window 10:00–10:45. |
| **Privilege activation lease** | Until when is the JIT role/grant activated? | PAM role from 10:03–10:33. |
| **Session lifetime** | Until when does an SSH/RDP/DB/web session stay connected and operable? | SSH session persists past 10:33 if not terminated. |
| **Token/credential lifetime** | Are access tokens, SSH certs, API keys, or vault checkouts still accepted by targets? | Token `exp=11:00`. |
| **Verification/closure deadline** | By when must the system prove privileges ended and close the case? | Verify and handle residual privileges per post-expiry SLA. |

### 2.1. An Expired Grant Can Still Have a Valid Session

~~~text
10:00  Emergency request approved for 45 minutes
10:05  PAM activates role on target
10:08  API issues access token valid for 60 minutes
10:45  Request business window expires
10:50  Old token still calls API because target checks only signature/exp
11:08  Token finally expires

If API permits action at 10:50 -> residual emergency privilege.
~~~

Token expiration time is not necessarily when permissions are re-evaluated. To enforce the boundary at 10:45, the target must **bind authorization lifetime** or support appropriate revocation/introspection/session invalidation.

### 2.2. Approval Expiry Does Not Mean Account Expiry

A backup break-glass account may **exist continuously** to stay ready for recovery, while the decision **authorizing use** of that account is time-bound. Do not delete the backup account after every incident if the recovery design requires it to exist; instead protect credentials, close sessions, rotate/reseal if policy requires, audit, and restore readiness.

### 2.3. Validity Does Not Equal Ticket "Closed"

Closing an incident ticket is **an early termination signal**. However, that signal must propagate to PAM/IdP/targets and execution denial must be verified. Never rely on `incident.status=CLOSED` in one system if the authorization API never reads or receives that state.

## 3. Time-Window Model and Termination Conditions

A policy typically defines:

- `notBefore` or `validFrom`: start of permitted window.
- `validUntil` or `expiresAt`: end boundary.
- `maxDuration`: limit per single activation.
- `absoluteDeadline`: hard cap **that cannot be exceeded** even with renewals, if policy specifies.
- `requestSubmissionDeadline`: approval can no longer activate after passing this limit.
- `incidentOrTaskState`: condition that business purpose remains valid.
- `earlyRevokeTriggers`: conditions forcing termination prior to expiry.
- `postUseVerificationSla`: deadline to complete verification; **does not extend privileges**.

### 3.1. Half-Open Intervals Prevent Boundary Ambiguity

~~~text
timeWindowValid(now) =
    validFrom <= now
    AND now < validUntil
~~~

With interval `[10:00, 10:45)`, privileges may be evaluated starting at **10:00:00**, and must **no longer be permitted** at exactly **10:45:00**. Standardize precision, timezone, clock skew, and trusted time sources.

This is **pseudocode**, not standard OIDC/SCIM/PAM syntax.

### 3.2. Computing Effective Expiry from Multiple Boundaries

~~~text
effectiveDeadline = minimum(
    approvedRequest.validUntil,
    incident.authorizedUntil,
    privilegedRole.leaseExpiresAt,
    policy.absoluteDeadline,
    currentAssignment.validUntil
)
~~~

Include only boundaries actually required by policy with clear semantics. If an element is missing/conflicting, never default it to `infinity`. Apply **fail-safe handling** or a separately governed emergency mechanism depending on operation type.

### 3.3. Early Termination When Purpose Ends

An emergency grant must be **revoked or suspended before `validUntil`** if:
- The incident is resolved and no tasks remain.
- The grantee proactively ends the session.
- Owner/risk approver withdraws approval.
- JML state transitions to Mover/Leaver, invalidating the basis.
- Security detects credential compromise or anomalous behavior.
- SoD conflict or policy change invalidates the grant.
- A mandatory compensating control fails.
- Recovery operations complete and elevated rights are no longer needed.

**Never interpret 45 minutes as a guaranteed minimum entitlement to keep working for 45 minutes**; it is typically a **maximum ceiling for a single approval**, not a minimum floor.

## 4. Choosing Duration Based on Risk and Operational Capability

Do not assign every emergency request the same duration merely for configuration convenience. Consider:

| Factor | Impact on Duration |
| --- | --- |
| **Privilege breadth** | Global IAM admin usually needs a tighter window than a log-read role. |
| **Resource impact** | Production and sensitive data require tighter controls than test environments. |
| **Revocability** | Targets lacking instant token revocation need tighter token limits/extra controls. |
| **Task length** | A few-minute restart differs from a multi-hour migration. |
| **Availability dependencies** | Offline IdP recovery differs from operations while PAM is healthy. |
| **Monitoring capability** | On-call/independent reviewers help detect completion and end early. |
| **Credential path** | Static secrets are harder to revoke than short-lived tokens or PAM-brokered capabilities. |
| **Safe re-issuance** | Approved extensions may be safer than issuing one long initial grant. |

### 4.1. Illustrative Durations, Not Mandatory Standards

| Illustrative Task | Candidate Duration to Evaluate | Conditions |
| --- | --- | --- |
| Restart a specific service | Short window, e.g., 15–45 minutes. | PAM/JIT, owner, logs, and target-scope. |
| Approved production config change | Bounded change window. | Ticket binding and scoped permissions. |
| Control-plane recovery in major outage | May need longer, split into phases. | Extensions/reviews, personnel and scope controls. |
| Sensitive data incident handling | Short and action/dataset restricted. | Prevent out-of-scope exports, independent audit. |
| Backup recovery account independent of IdP | Account may persist; **on-call emergency usage** is time-bound. | Custody, alerting, rotation/resealing, post-use audit. |

These timeframes are **educational examples**, not mandatory SLAs or product defaults. Choose based on policy and controllable **actual access**.

### 4.2. Do Not Mechanically Optimize for "Shortest Possible Duration"

A duration too short to safely complete recovery steps forces engineers into repeated renewals, rushed mistakes, or workarounds with unmanaged credentials. Good design sets a **duration sufficient for the task**, paired with action/resource bounds, early termination, monitoring, and smooth renewal workflows without auto-opening rights.

## 5. Flow for Activating Time-Bounded Emergency Privileges

~~~mermaid
flowchart TD
    I["Justified incident / emergency need"] --> Q["Identify actor, target, action, business scope"]
    Q --> E{"Safe normal/JIT path available?"}
    E -->|Yes| J["PAM/JIT per policy"]
    E -->|No, dependency outage| B["Pre-designed break-glass pathway"]
    J --> A["Identity + approval/eligibility + SoD"]
    B --> A
    A --> W["Compute validFrom, validUntil, max duration"]
    W --> C["Credential/session protection + monitoring ready"]
    C --> P["Grant/activate exact target and scope"]
    P --> V["Readback + verify PEP enforcement"]
    V --> M["Monitor, early termination triggers"]
    M --> X["Expiry / early close / JML change"]
    X --> R["Revoke role/session/token/credential in scope"]
    R --> Z{"Actual emergency access blocked?"}
    Z -->|Yes| D["VERIFIED_CLOSED + audit"]
    Z -->|No| F["Containment + remediation owner/SLA"]
    F --> R
~~~

### 5.1. Prepare Before Incidents

Emergency access is very hard to design while the management system itself is failing. Know beforehand:
- Who may activate or request emergency paths?
- How is identity verified if the IdP is down?
- How can evidence/tickets be recorded **offline** or via fallback paths?
- What are the minimal resources/actions needed for recovery?
- Who holds credentials or administers the vault?
- How are independent logs written and alerts delivered?
- What are usage durations and extension rules?
- Once IdP/PAM recover, how are revocation, rotation, and reconciliation executed?
- Has recovery been tested periodically without harming availability?

### 5.2. Activation Is an Audited Action

A good activation record links:
`incidentId`, `activationId`, `personIdentityId`, `targetAccountId`, `action`, `resourceScope`, `validFrom`, `validUntil`, `approverIdentityId` (when required), `policyVersion`, and status. When using a shared break-glass account, record **who actually retrieved the credential** via a trusted channel with oversight/reconciliation.

### 5.3. Do Not Grant GlobalAdmin When Only a Restart Is Needed

Even during emergencies, least privilege remains usable:
- Role/operator capability scoped to a single service.
- Namespace/project-scoped permissions.
- Temporary activation of a single action through a broker.
- Pre-reviewed runbooks/scripts limiting commands and resources.
- Tokens bound to audience/action/resource instead of cloud-wide tokens.

**An emergency is not a blanket exception to authorization principles.** If legacy platforms prevent technical narrowing, document residual risk, apply monitoring, tighten duration, and plan improvements.

## 6. Authentication Conditions and Independence During IdP/PAM Outages

### 6.1. Two Paths Have Different Needs

**Normal path:** IdP/SSO authenticates; PAM/JIT checks eligibility, approval, step-up MFA, and activates roles.

**Fallback path:** when IdP/PAM or management networks fail, a **sufficiently independent recovery path** is needed to repair the fault. If recovery credentials **depend entirely on the very IdP/PAM that failed**, break-glass exists in name only.

### 6.2. Protect Break-Glass Without Locking Out Recovery

Balance carefully:
- Credentials or authenticators stored securely with an emergency retrieval process.
- Ability to verify the user via mechanisms **aligned with the failure mode**.
- Enough trained, authorized personnel; avoid dependence on one individual.
- Reduce non-emergency misuse via custody, alerting, monitoring, and reviews.
- Never lock/rotate all recovery credentials simultaneously without a working fallback.
- Periodically test access paths, ensuring no hidden dependency on outaged SSO/PAM.

There is no universal instruction to "disable MFA" for break-glass: platforms vary in emergency account AuthN designs; follow product specs and the threat model with valid **compensating controls**.

### 6.3. Offline Approval and Post-Incident Review Records

When ticketing/approval systems are offline, use a **pre-approved emergency fallback process**: two independent individuals record the decision on an operational channel with timestamps and scope, then ingest evidence post-recovery. Never backdate approval timestamps or attach names of approvers who did not participate.

**Post-incident review does not retroactively legitimize prohibited actions**, yet verifies proper use of authorized emergency procedures and fixes drift.

## 7. PAM/JIT: Activation, Session, and Credential Lifetimes

### 7.1. Four Layers to Examine

| Layer | Lifetime Operation | Required Check |
| --- | --- | --- |
| **Eligibility** | Permitted to request a role within scope. | Does eligibility still align with JML/SoD? |
| **Activation** | JIT grant active from `validFrom` to `validUntil`. | Do PAM and target agree on TTL? |
| **Session** | Connection to DB/SSH/RDP or privileged UI. | Does expiry sever connections or block further actions? |
| **Credential** | Checked-out secret, issued SSH cert/token. | Can it be used directly after PAM closes the session? |

### 7.2. Credential Checkout Is Not an Instantly Revocable Token

If a user copied a root password, 30 minutes later they do not "lose access" just because vault checkout is marked expired. Verify:
- Was the password rotated/disabled post-checkout per policy?
- Are direct sessions still using that credential?
- Can broker/proxy mechanisms avoid exposing raw credentials?
- Do other secrets or backdoor accounts retain access paths?
- Could rotation affect other emergency accounts or cause a lockout?

### 7.3. Session Recording Differs from Enforcement

PAM may record sessions, yet **does not necessarily terminate sessions on time**. Alongside recording, apply **session TTL/termination, command allowlists, target policies, and revocation**. Where mid-session termination is unsupported, document the risk and set appropriate limits/containment.

### 7.4. Distinguish Eligible vs. Active on Mover/Leaver

When an engineer leaves Operations:
- **Remove eligibility** to request production roles if assignment ended.
- **Terminate active activations** per policy.
- Check issued **credentials/sessions**.
- Confirm app/cloud targets retain no direct grants.
- Never keep JIT eligibility simply because the user rarely activates it.

## 8. IdP/SSO, OAuth Tokens, and Runtime Conditions

### 8.1. A Signature-Valid Token May No Longer Be Authorized

An OAuth access token may be issued while a user holds an emergency grant. When the grant expires, the token **still has `exp` in the future**. If the resource server checks only signature, issuer, audience, and `exp` while trusting stale role claims, privileges can **outlive the emergency window**.

Options (depending on system):
- **Access token TTL** capped not to exceed activation lifetime if issued specifically for emergencies.
- **Opaque tokens + introspection** checking current session/grant state.
- **Request-time authorization** querying current emergency grant state and resource scope.
- **Revocation/invalidation** of tokens/sessions/refresh tokens upon triggers.
- **Policy/entitlement versioning** to invalidate cached authorizations.
- **Short-lived scoped capabilities** bound to action/resource/audience.
- Monitoring propagation lag between IdP, gateway, and target.

Not every application supports instant JWT revocation. Document the **maximum residual privilege window by design** and mitigations rather than making impossible promises.

### 8.2. OIDC ID Token Differs from OAuth Access Token

**ID tokens** serve authentication at the relying party; **access tokens** serve resource servers. Never use ID tokens as API credentials or "all-purpose admin passes." Claims like `amr/acr` may prove auth methods/assurance per IdP trust, yet **do not prove an incident remains active** or a JIT grant remains valid.

### 8.3. SSO Sessions vs. Application Sessions

Signing out of the IdP does not guarantee **application sessions** across every SaaS close immediately. Likewise, removing a SCIM Group does not necessarily clear app session cookies. When an emergency ends, check **each target's session/token lifecycle**, not merely SSO portal logout.

## 9. SCIM and Deprovisioning Emergency Privileges

**SCIM 2.0** typically supports User and Group provisioning; it **does not universally define an "emergency lease" or guarantee sessions/tokens stop immediately upon Group removal**. One target may map SCIM Groups to internal roles; another relies on custom APIs or PAM.

### 9.1. Example: Group Membership as Privilege Path

~~~text
IAM emergency approval
  -> IdP group emergency-platform-operators
  -> SCIM Group mapping at SaaS target
  -> Target role emergency-admin
  -> API permission production:restart
~~~

Upon expiry:
1. Remove membership **at the proper source of authority**.
2. Sync via SCIM if supported by the target.
3. Read back Group/User membership at target.
4. Verify app role mappings and effective permissions.
5. Evaluate issued sessions/tokens.
6. Open remediation if roles or sessions remain active.

### 9.2. Do Not Replace Whole Groups from Stale Snapshots

When removing one member via SCIM PATCH, target that specific member if supported, or use controlled equivalent APIs. Sending PUT with a full list from a stale snapshot can overwrite newly added valid memberships. For APIs using ETag/If-Match or versions, use proper concurrency handling and readback.

### 9.3. Dynamic Groups Can Re-Provision Privileges

If a Group is computed dynamically from `department` or `emergencyEligible=true`, manual removal may be re-added by policy. Fix **the authoritative rule/attribute/grant source** and verify against re-provisioning post-deadline. Never falsify HRIS data just to block access; adjust conditions or entitlements at the authoritative source.

## 10. RBAC/ABAC: Duration Must Be Understood by the PEP

**RBAC** assigns privileges via roles; **ABAC** evaluates subject, action, resource, and environment. For emergencies, an assigned role does not authorize an action if:
- Identity is Leaver.
- Incident/ticket is no longer valid.
- `now >= emergencyGrant.validUntil`.
- Resource falls outside approved scope.
- MFA/device/session requirements fail.
- SoD or mandatory policy blocks it.

~~~text
permitEmergencyAction =
    subject.accountState == ACTIVE
    AND hasApprovedScopedPermission(subject, action, resource)
    AND emergencyGrant.status == ACTIVE
    AND emergencyGrant.validFrom <= trustedNow
    AND trustedNow < emergencyGrant.validUntil
    AND incident.isAuthorizedAndOpen
    AND resource.tenantId == emergencyGrant.tenantId
    AND resource.resourceId in emergencyGrant.allowedResources
    AND requiredAuthenticationAndSoDControlsSatisfied
~~~

This is **policy pseudocode**. Fields must originate from trusted sources (IAM/IGA, PAM, resource database, risk/approval systems). Never trust client-sent flags like `emergency=true` or `expiresAt=tomorrow`.

### 10.1. PDP, PIP, and PEP

| Component | Role |
| --- | --- |
| **PAP** | Manages/approves emergency policies and exceptions. |
| **PIP** | Retrieves authoritative identity/JML, incident, grant, resource, and risk attributes. |
| **PDP** | Evaluates roles + conditions and returns Permit/Deny per engine semantics. |
| **PEP** | Enforces at APIs, gateways, services, or sensitive data layers. |

**PDP Permit without proper PEP resource checks** can cause BOLA/IDOR or scope overreach. Run negative tests on specific actions/resources; include bulk/export APIs and direct access paths.

### 10.2. Never "Fail-Open Every API" When PDP Fails

In normal flows, if the policy engine lacks reliable time-limit data, sensitive privileges should **fail-safe** by design. For recovery when the PDP itself fails, build a **separate, evaluated, controlled emergency path**, rather than defaulting timeouts to `Permit` for everyone.

## 11. Extensions, Shortening, and Total Duration Caps

### 11.1. Extending Is Not Directly Editing `expiresAt`

When recovery takes longer than planned, an **extension** must be a new decision or controlled workflow branch recording:
- Why work/incident remains open.
- Requester and beneficiary remain eligible.
- Time already elapsed and proposed additional time.
- Risk impact and that privileges/actions remain minimal.
- Independent owner/approver where policy requires.
- Controls/monitoring remain operational.
- `absoluteDeadline` cap if applicable.
- Policy version, approval evidence, and extension count.

Directly running `UPDATE grant SET expiresAt = ...` without authorization/review can turn short-lived emergencies into standing privileges.

### 11.2. Consecutive Self-Extensions Can Disguise Standing Privileges

~~~text
Request A: 30 minutes
Extension 1: +30 minutes
Extension 2: +30 minutes
...
Extension 20: +30 minutes

Without an absolute bound and review:
  A "temporary" privilege becomes a multi-hour/multi-day privilege.
~~~

Enforce a **total duration cap or higher-tier escalation** per policy, requiring a **new request/risk review** at thresholds. No universal cap applies globally; tailor to risk and workflow.

### 11.3. Renewing Before vs. After Expiry

- **Before expiry:** new request must be approved and updated across policy/target prior to the limit, preventing uncontrolled extension.
- **After expiry:** never silently "backdate restored validity"; require a **new activation** with timestamp, actor, approval, and current eligibility checks.
- **During an outage:** use an audited independent emergency extension protocol; enter evidence post-incident **without falsifying decision timestamps**.

### 11.4. Early Revocation

If an incident closes at 10:20 despite a 10:45 role limit, the workflow should trigger revocation immediately per policy, not wait out the remaining 25 minutes. Targets must respect early termination via revocation/events or runtime policy rather than clinging to stale `validUntil`.

## 12. JML: Emergency Duration Depends on the Identity Lifecycle

### 12.1. Joiner

A new hire does not automatically gain emergency eligibility simply for having the job title "Engineer." Require:
1. Identity proofing and verification of employment/assignment.
2. Mapping person → IdP account → privileged account.
3. Business/security owner approves appropriate eligibility.
4. MFA/privileged access enrollment per policy.
5. Allow emergency activation only with valid duties and incident.
6. Never activate before assignment `startDate` barring explicit onboarding exceptions.
7. Readback and test that privileges are not active by default.

### 12.2. Mover

When an employee transfers from Operations to Finance, they may still hold emergency sessions or tokens from old duties. Mover must trigger:
- Re-evaluating emergency eligibility and active activations.
- Revoking obsolete roles/groups/PAM grants.
- Reviewing separate time-/scope-bound handover exceptions if truly needed.
- Checking stale SSO claims/attributes, tokens, and sessions.
- Preventing production rights from lingering merely because the original ticket has not expired.

### 12.3. Leaver

**An effective Leaver is typically an urgent revocation trigger regardless of how much approved window remains.** Per policy:
- Disable IdP/SSO account for new access.
- Remove SCIM/target entitlements and direct grants.
- Terminate PAM/JIT eligibility/activations.
- Handle privileged/local accounts and credentials.
- Revoke/rotate tokens, API keys, SSH keys/certificates where applicable.
- Inspect app sessions, break-glass custody, and everyone who knew credentials.
- Read back actual access; open remediation if unblocked.

**Never wait for quarterly reviewers or an emergency approver to click "allow revoke"** once HRIS/contractor sources invalidate the policy basis.

### 12.4. Rehire

If a rehired person reuses an email or IAM identity per policy, never auto-restore historical emergency eligibility, old privileged accounts, or old exemptions/activations. Recompute assignment, proofing/binding, and approvals.

## 13. Emergency Access for Service Accounts and Workloads

A recovery workload may need high cloud/DB privileges briefly, yet **lacks human HR Joiner–Mover–Leaver events**. It has a **service lifecycle**, team owner, and distinct credentials/trusts.

### 13.1. Workload Recovery Lease

Example data recovery job:
- Workload identity: `backup-restore-job`.
- Business owner: `storage-platform`.
- Target: `backup-vault-vn`.
- Action: `backup:restore` into a specific bucket or cluster.
- Trigger: approved incident/recovery ticket.
- Lease: has `validFrom`, `validUntil`, absolute bound.
- Credential: managed identity/federation or appropriate short-lived token.
- Monitoring: job ID, artifact version, resource scope, outcome.
- End: revoke role/token/lease, verify no privileges remain.

### 13.2. Never Use One Static Key Across All Environments

An org-wide API key hardcoded into an emergency pipeline can be copied and reused post-incident. Prefer **short-lived scoped workload credentials**; if legacy targets only support static secrets, apply vault/custody, rotation, network/resource scoping, and replacement plans.

### 13.3. Human Owner Leaves the Organization

When the engineer owning a workload becomes a Leaver:
1. Transfer service owner/sponsor.
2. Revoke personal access to vault/CI/CD/IAM.
3. Assess credentials that person could have extracted.
4. Rotate/revoke at-risk credentials under operational control.
5. Re-evaluate the workload's emergency eligibility.
6. Never delete critical recovery workloads solely because an individual departed.

### 13.4. Workload Identity Does Not Equal Human MFA

Workloads may use mTLS, workload federation, managed identities, or private-key JWT per policy. Those are machine-to-machine auth mechanisms, not **human MFA**. Approvals/SoD for unlocking workload privileges must bind to the accountable owner and human approvers.

## 14. Time Synchronization, Clock Skew, and Expiry Boundaries

### 14.1. Never Trust Client Device Clocks

Users can change local machine time. The `now` used for emergency decisions must come from **server/PDP/target** or an architecturally trusted clock. Never use frontend `Date.now()` as the sole control.

### 14.2. Store Instants, Display Timezones Clearly

Example stored boundary:

~~~text
validFrom  = 2026-12-02T10:00:00+07:00
validUntil = 2026-12-02T10:45:00+07:00

Equivalent UTC:
2026-12-02T03:00:00Z to 2026-12-02T03:45:00Z
~~~

UI displays can use the operator's timezone, while comparisons must evaluate **normalized instants**. Never interpret `23:59:59` casually as "end of day" while dropping milliseconds or offsets.

### 14.3. Clock Skew Is No Excuse to Silently Grant Extra Time

Token validation may allow clock tolerance for `iat/nbf/exp` per system design. However, **emergency policy deadlines** may require tighter precision. If tolerance is permitted, calculate **maximum acceptable drift** and its consequences. Never let each layer add its own tolerance, stretching privileges past design bounds.

### 14.4. Cache TTL and Eventual Consistency

A system might cache `Permit` for 10 minutes. If an emergency grant expires right after caching, the PEP could continue permitting actions until cache expiry unless bounded by the deadline.

Architectural solutions:
- Cache decisions **no longer than remaining grant lifetime**.
- Bind cache keys to subject/action/resource/grant version.
- Invalidate caches upon revocation/incident closure/JML changes.
- Enforce denial at target when `now >= validUntil`.
- Test behavior during PIP/PDP timeouts or message queue delays.

### 14.5. TOCTOU: Time-of-Check to Time-of-Use

For highly sensitive operations, a grant might be valid at request start yet expire **before commit**. Define whether an action is atomic or multi-step; apply transaction/version checks, signed short-lived capabilities, step boundaries, and policy-controlled task continuation. Do not abort recovery operations mid-flight in a dangerous state just because a clock ticked past expiry without **safe stop/checkpoint** design.

## 15. Architecture Under Broken Control Planes and Fail-Safe Handling

Emergencies frequently strike precisely when access management components fail—the hardest aspect of enforcing time limits.

### 15.1. Dual-Path Model

~~~mermaid
flowchart LR
    U["Authorized operator"] --> A{"IAM/IdP/PAM online?"}
    A -->|Yes| J["Normal JIT + MFA + approval"]
    A -->|No| B["Pre-designed break-glass path"]
    J --> T["Target emergency capability"]
    B --> T
    T --> L["Independent logs + monitoring"]
    L --> R["Revoke/rotate/reseal after use"]
    R --> V["Post-incident reconciliation + verification"]
~~~

**Fallback paths must be tested against the dependency graph**: if retrieving a vault token depends on the failing IdP, the fallback fails. If using persistent recovery credentials, compensate with custody, alerts, scope, and audits. No "IAM TTL" alone solves every outage.

### 15.2. When Offline Auto-Revocation Is Impossible

An isolated recovery target may lose IAM connectivity during an incident. Never claim reaching `validUntil` instantaneously revokes access if the target lacks enforcement or a trusted clock/lease.

Design must clarify:
- Can **local enforcement** read expiry and block?
- Are credentials self-expiring (e.g., certificates)?
- Can local credentials be rotated post-recovery?
- Can network access be severed or privileges isolated as temporary containment?
- Which log/custody channels work offline?
- Post-recovery, who must reconcile and verify?
- Who accepts residual privilege risk during outages, and within what scope?

### 15.3. Availability Does Not Justify System-Wide Fail-Open

Never configure "if PDP times out, allow all admin APIs." That is an **exploitable bypass**. Instead, prepare a separate, bounded **narrow break-glass channel** aligned to recovery scenarios.

### 15.4. Protecting Emergency Credential Sources

- Maintain multiple qualified recovery personnel/teams per policy to avoid single points of failure.
- Keep credentials out of public docs, chats, or source code.
- Maintain issuance/sealing/post-use rotation workflows.
- Alert on every emergency account access whenever observability functions.
- Periodically test both **usability** and **termination procedures**.
- Separate human identity from shared recovery accounts via custody/session logs where feasible.

## 16. Renewal, Extension, and Independent Approval

### 16.1. Who Can Extend?

Depending on risk, an extension may require:
- Incident commander/business owner confirming the incident continues.
- Resource owner confirming accurate targets/actions.
- Security/risk owner accepting continued privileged duration.
- Independent PAM approver/SoD reviewer where required.
- Beneficiary barred from self-signing when policy mandates independence.

An administrative emergency account must never alter **the approval policy or absolute deadline** of its own request.

### 16.2. Decisions Must Bind to Snapshots

~~~text
Extension V1: service:restart, cluster-vn-2, until 10:45
Extension V2: cloud:owner, all-clusters, until 18:00

V2 changes action/scope/risk:
  Approval for V1 cannot be treated as approving V2.
~~~

Include `requestVersion`/scope hash, approval timestamp, and signer. Any material change requires re-evaluation and re-approval per policy.

### 16.3. Escalation When Approvers Are Absent

Timeouts should trigger reminders, authorized alternate approvers, escalation, or an independent emergency route. Never auto-extend privileged access simply because "nobody clicked deny."

## 17. Post-Emergency Revocation: Closing Every Path Properly

### 17.1. Layered Checklist

| Access Path | Required Action on Expiry | Evidence |
| --- | --- | --- |
| **PAM/JIT grant** | Deactivate and remove temporary role. | PAM state + target readback. |
| **IdP group/role** | Remove authoritative source grant; sync to target. | IdP/SCIM Group membership absent. |
| **Application direct grant** | Delete resource-scoped entitlement. | App/cloud/DB permission readback. |
| **Privileged/local account** | Disable/lock if single-use emergency; or reset custody if long-term recovery account. | Target login/access state, credential audit. |
| **SSH/RDP/DB session** | Terminate or restrict further commands per capability. | Session inventory/target enforcement evidence. |
| **OAuth access/refresh token** | Revoke/invalidate or enforce request-time expiry. | Token status/introspection/API authorization. |
| **PAT, API key, SSH key/cert** | Revoke/rotate/expire by credential type. | Credential inventory + verification. |
| **Break-glass credential** | Rotate/reseal as needed, update custody, ensure readiness for next incident. | Credential rotation/custody evidence. |
| **Delegated/admin approvals** | Cancel obsolete exceptions/delegations. | Approval/exception registry. |
| **Audit/monitoring** | Reconcile actions and anomaly alerts. | Review outcome, incident closure. |

### 17.2. "Revoked" Differs from "Cannot Be Re-Used"

To prevent an emergency role from turning back on, check for:
- Dynamic group rules re-granting it.
- Scheduled provisioning jobs.
- Uninventoried local admin accounts.
- Nested groups or role hierarchies conveying equivalent permissions.
- Resource policies and IAM trusts enabling impersonation.
- Previously extracted secrets or tokens.
- Stale activation requests retried after expiry.

**Reading back one Group does not prove every grant path is gone** when the goal is revoking effective privileged access.

### 17.3. Closing Cases with Residual Access

If privileges linger:
- Mark `REMEDIATION_REQUIRED`, never `VERIFIED_CLOSED`.
- Classify severity by action/resource and remaining exposure window.
- Contain via policy deny, credential disable, network isolation, or approved mitigations.
- Assign a target owner and deadline.
- Preserve logs, traces, and evidence.
- Repeat safe readback/negative tests after fixing.
- Escalate if exceeding the revocation SLA.

## 18. State Machine for an Emergency Activation

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> VALIDATED: identity + incident + policy
    VALIDATED --> APPROVED: mandatory approvals
    APPROVED --> READY: controls and target available
    READY --> ACTIVE: activate scoped grant
    ACTIVE --> ENDING: operator stops / incident closed
    ACTIVE --> EXPIRED: validUntil reached
    ACTIVE --> SUSPENDED: risk or control failure
    ENDING --> REVOKING
    EXPIRED --> REVOKING
    SUSPENDED --> REVOKING
    REVOKING --> PENDING_RECONCILIATION
    PENDING_RECONCILIATION --> VERIFIED_CLOSED: actual access blocked
    PENDING_RECONCILIATION --> REMEDIATION_REQUIRED: privilege persists
    REMEDIATION_REQUIRED --> REVOKING: containment + fix
    VERIFIED_CLOSED --> [*]
~~~

**This is an illustrative model**, not mandatory PAM/IGA states. An offline break-glass flow can collect evidence after recovery, yet must never fabricate pre-recovery verification while offline.

### 18.1. Invariants to Maintain

- Never active before `validFrom` or after `validUntil` per granted privilege.
- Never expand scope/actions post-approval without re-approval.
- A Leaver user must not retain routine emergency access merely because the deadline has not arrived.
- Extensions must obey risk/authority constraints, never direct expiry edits.
- Stale tokens/sessions must not bypass deadlines when policy requires blocking.
- A Canceled/Expired activation must never reactivate via retries.
- Loss of mandatory monitoring/controls requires policy-aligned fail-safe behavior.
- Never treat `EXPIRED` as `VERIFIED_CLOSED` prior to reconciliation.

## 19. Pseudocode: Issuing a Lease and Enforcing at Request Time

### 19.1. Issuing a Narrow Activation

~~~text
function activateEmergency(request, trustedNow):
    identity = resolveAuthoritativeIdentity(request.beneficiary)
    incident = loadApprovedIncident(request.incidentId)
    policy = loadEmergencyPolicy(request.policyId)
    target = resolveTargetAndResource(request)

    require identity.active
    require identity.eligibleForEmergencyRole(request.role, target)
    require incident.isOpenAndAuthorized
    require request.hasRequiredApprovals(policy)
    require request.passesSoDAndRiskChecks
    require request.scopeIsWithinApprovedBoundaries
    require emergencyControlsAreReady

    start = max(trustedNow, request.validFrom)
    end = min(
        start + policy.maxActivationDuration,
        request.validUntil,
        incident.authorizedUntil,
        identity.assignmentValidUntil,
        policy.absoluteDeadline
    )
    require end > start

    grant = provisionScopedEmergencyGrantOnce(
        identity, target, request.action, request.resourceScope,
        start, end, request.version, request.idempotencyKey
    )

    readbackAndVerifyActivation(grant)
    return grant
~~~

Pseudocode is not directly runnable; systems differ in policies and data schemas. If `identity.assignmentValidUntil` or `policy.absoluteDeadline` is unset, define clear policy semantics rather than arbitrary defaults.

### 19.2. Checking at the PEP

~~~text
function authorizeEmergencyAction(subject, action, resource, context):
    require authenticationAndTokenValidationPass(context)
    require subject.identityActive
    require resource.existsAndTrusted

    grant = findActiveEmergencyGrant(subject, action, resource)

    if grant missing:
        return DENY

    now = trustedServerTime()
    if now < grant.validFrom or now >= grant.validUntil:
        return DENY

    if grant.revoked or grant.suspended:
        return DENY

    if grant.incidentClosedOrApprovalWithdrawn:
        return DENY

    if not grant.scopeCovers(action, resource):
        return DENY

    if not requiredMfaSoDAndMonitoringConditionsSatisfied:
        return DENY

    return PERMIT_FOR_THIS_ACTION_AND_RESOURCE
~~~

This is a conceptual skeleton: implementations require remaining authorization checks, object-level scope, transaction integrity, logging, policy semantics, and accurate time handling. Never cache a `Permit` indefinitely past the deadline.

### 19.3. Computing Token Expiry

If issuing a **dedicated access token for an emergency lease** where targets trust the token at request time, enforce:

~~~text
token.expiresAt <= emergencyGrant.validUntil
token.audience == intendedResourceServer
token.scope subset_of emergencyGrant.approvedActions
~~~

This reduces risk yet **is insufficient** when an incident closes early, a user becomes Leaver, or a token is compromised: revocation/request-time authorization may still be required. Never substitute an ID token for an access token.

## 20. Concurrency, Idempotency, and Boundary Edge Cases

| Scenario | Risk | Control |
| --- | --- | --- |
| Approval arrives just as user becomes Leaver. | Unjustified privilege granted. | Revalidate JML before grant and at target. |
| Two approvers sign simultaneously; two workers provision. | Duplicate grant or unintended TTL increase. | Atomic finalization, idempotency key. |
| Renewal sent post-deadline arrives late from queue. | Stale grant revives. | Deadline/version check in worker. |
| Incident closes mid-activation processing. | Role becomes active after emergency ended. | Current incident revalidation. |
| SCIM PATCH times out after target already removed group. | Wrong retry or overwrite. | Target readback and idempotent reconcile. |
| Token issued right before expiry. | Token outlives lease. | Bound token TTL, resource authorization checks. |
| Cached Permit survives revocation. | Exceeds deadline/early stop. | Cache bounded by remaining lease and invalidation. |
| Target clock lags behind PDP. | Privileges outlast design boundary. | Clock sync, skew budget, safe boundaries. |
| Recovery target loses network. | Never receives revoke event. | Local expiry enforcement, containment, and post-recovery reconciliation. |
| Post-use rotation breaks the sole recovery account. | Future recovery path lost. | Tested rotation/resealing with independent recovery readiness. |
| Session runs critical write when window expires. | Corrupted data if killed mid-write. | Transaction-safe stopping and pre-designed checkpoints. |

### 20.1. Idempotency Key Bound to Version and Target

~~~text
activationKey =
    emergencyRequestId + ":" +
    requestVersion + ":" +
    targetAccountId + ":" +
    approvedScopeHash
~~~

The same request/version must never spawn multiple silent grants or **stack durations** on retries. For post-timeout retries, read back target/activation state first.

### 20.2. Controlling JML Change Races

An activation worker might see an employee ACTIVE at 10:00:00, HRIS marks Leaver at 10:00:01, and the worker grants admin at 10:00:02. Establish policies on **authoritative timestamps, event ordering, pre-commit version/state checks, and revocation workers** to shrink the window. High-impact actions may require request-time PEP checks rather than trusting a single employee status snapshot.

## 21. Sample JSON Event and Duration Evidence

~~~json
{
  "eventId": "emergency-activation-2026-0482",
  "correlationId": "incident-2026-482",
  "actorIdentityId": "person-2048",
  "target": {
    "system": "production-platform",
    "accountRef": "ops-admin-2048",
    "resourceRef": "cluster-vn-2/service-catalog",
    "actions": ["service:restart"]
  },
  "approval": {
    "policyId": "emergency-jit-v4",
    "requestVersion": 2,
    "resourceOwnerRef": "person-901",
    "riskOwnerRef": "person-902"
  },
  "window": {
    "validFrom": "2026-12-02T10:00:00+07:00",
    "validUntil": "2026-12-02T10:45:00+07:00",
    "absoluteDeadline": "2026-12-02T12:00:00+07:00"
  },
  "activation": {
    "status": "ACTIVE",
    "pamActivationId": "pam-act-0482",
    "targetReadback": "SCOPE_MATCHED"
  },
  "revocation": {
    "trigger": null,
    "status": "NOT_YET_DUE"
  },
  "verification": {
    "status": "PENDING"
  }
}
~~~

**This is illustrative internal JSON**, not a standard SCIM/PAM/OIDC schema. Once revoked, append timestamps, actions, connector, session/token checks, target readback, and outcome. Never log passwords, private keys, OTPs, full tokens, or unnecessary sensitive data.

### 21.1. Required Audit Sequence

~~~text
EMERGENCY_REQUESTED
IDENTITY_AND_ELIGIBILITY_CHECKED
MANDATORY_APPROVALS_RECORDED
SCOPE_AND_DURATION_CALCULATED
GRANT_ACTIVATION_STARTED
TARGET_GRANT_READBACK_VERIFIED
PRIVILEGED_ACTION_RECORDED
INCIDENT_CLOSED_OR_LEASE_EXPIRED
GRANT_DEACTIVATION_STARTED
SESSION_TOKEN_CREDENTIAL_REVIEWED
TARGET_EFFECTIVE_ACCESS_VERIFIED
EMERGENCY_CASE_CLOSED_OR_REMEDIATION_OPENED
~~~

For offline break-glass, **manual custody and decision evidence** may be collected mid-incident and ingested afterward. Keep true timestamps, actual actors, and document ingestion delays; never rewrite history to "look like an online system."

### 21.2. Distinguishing Four Evidence Milestones

| Milestone | Question |
| --- | --- |
| **ApprovedAt** | Who authorized the emergency path, within what scope/window? |
| **ActivatedAt** | When did the target actually hold the grant? |
| **RevokedAt** | When did commands or policy block privileges? |
| **VerifiedAt** | When did evidence confirm actions are no longer permitted? |

If `RevokedAt=10:45` yet `VerifiedAt=11:20` and target logs show a privileged action at 11:00, report a **residual-access breach** instead of collapsing both into "finished at 10:45."

## 22. End-to-End Scenario: IdP Fails and Engineer Must Recover

**Context:** An enterprise operates HRIS/IAM, IdP SSO, PAM/JIT, cloud, and apps partially supporting SCIM. At 10:00 the IdP fails, preventing engineers from signing in via SSO to fix configuration.

### 22.1. Normal JIT Path Is Unavailable

Lan is the on-call SRE, but PAM requires IdP sign-in. If every emergency path depended on PAM/IdP, the enterprise could **lose the ability to recover the IdP itself**. Thus a **pre-prepared and tested break-glass path** is required.

### 22.2. Activating via the Fallback Workflow

- Incident commander confirms incident scope and start time.
- Authorized personnel per custody policy retrieve emergency credentials.
- Two-person procedures or equivalent controls apply where mandatory and available.
- Record actual operator identity, target account, resource, action, and deadline.
- Use only privileges needed to restore IdP/control plane.
- Activate remaining available independent alerts/logging; protect evidence post-incident.

**Never let arbitrary employees use recovery credentials** merely because SSO is down.

### 22.3. Duration Challenges

Policy permits usage within a recovery window until 10:45, yet work remains unfinished at 10:35. The team must request an **extension** via the prepared emergency protocol. If online approval is down, record the genuine decision via the fallback path with a risk owner and total time cap.

If the recovery account credential **does not auto-expire**, custody and usage-window controls remain valuable, yet **never claim the target auto-locked at 10:45** if it does not enforce deadlines. Define explicit conditions to remove/fix privileges, rotate/reseal post-incident, and verify in practice.

### 22.4. Once the IdP Recovers

1. Stop using the break-glass account.
2. Terminate emergency sessions where feasible.
3. Rotate or reseal credentials per policy, maintaining recovery readiness.
4. Remove temporary roles/groups/direct grants added during repair.
5. Inspect issued tokens/keys/credentials.
6. Reconcile security/IdP config for any out-of-scope edits.
7. Read back privileges across cloud/IdP/SCIM targets and verify post-window actions are blocked.
8. Independently audit all actions; close the incident or open remediation.

### 22.5. If Lan Becomes a Leaver Before Case Closure

HRIS events must trigger revocation of personal access, PAM/JIT eligibility, and sessions/tokens per policy; evaluate break-glass credentials Lan knew. Never wait for the incident postmortem. Recovery paths for remaining staff must stay functional.

**Lesson:** A backup account may need to exist for availability, yet **using privileges through that account** must be bounded, monitored, and concluded with **target evidence**; never use "IdP was down" as an excuse to skip governance.

## 23. Scenario: JIT Expires Yet JWT and SSH Session Survive

**Context:** An engineer receives JIT `database:maintain` from 14:00–14:30.

### 23.1. What Happens

- 14:00: PAM role active.
- 14:05: Engineer opens DB session via broker.
- 14:10: Client obtains access token expiring at 15:10.
- 14:30: PAM UI shows `EXPIRED`.
- 14:35: Engineer still runs DB operations through the session.
- 14:40: A REST API continues accepting the old token.

### 23.2. Analysis

At least **two residual paths** exist:
1. The DB session was not blocked when the activation lease expired.
2. The API token was not bound to the emergency deadline/current authorization.

### 23.3. Remediation

- Define session termination/command enforcement when PAM leases end.
- Consider grant-bound token `exp` or runtime authorization checks.
- Trigger appropriate revocations/invalidations on early incident closure.
- Read back both PAM state and target sessions/tokens.
- Run a **non-destructive** post-expiry test in an authorized environment/subject.
- Report remediation/incident if targets keep granting privileges past SLA.

**Never delete logs or "adjust `validUntil` to 15:10" to retroactively legalize lingering access.**

## 24. Scenario: Backup Recovery Workload

**Context:** A `backup-restore` job normally only reads metadata. During a data loss incident, the job needs `backup:restore` on a specific resource.

### 24.1. Scoping Approach

- Verify workload identity via appropriate trust.
- Service owner and incident owner confirm scope.
- Issue a temporary role/credential scoped to the backup vault and restore target.
- Set a lease with sufficient duration, absolute cap, and monitoring.
- Execute only approved artifact/job versions.
- Once finished, revoke role/secret, end job sessions, and read back permissions.
- Owner team stays accountable; never allow "a bot to self-request, self-approve, and self-grant admin."

### 24.2. Post-Incident Risk

A static API key used for recovery might remain in environment variables, logs, or artifacts. Whenever high-privilege credentials are used, evaluate exposure and rotation. If the job keeps running under an admin role post-recovery, that is **workload residual privilege** requiring remediation.

## 25. Emergency Access Duration Test Matrix

| Test | Scenario | Expected Result |
| --- | --- | --- |
| **T1 — Before start** | Attempt at `now < validFrom`. | Deny; no early activation. |
| **T2 — At start** | `now == validFrom` and all conditions valid. | Permit exact scope if policy allows. |
| **T3 — At expiry** | `now == validUntil`. | Deny actions lacking current basis. |
| **T4 — Past expiry** | Old token/session tries action post-deadline. | Deny per revocation/enforcement policy. |
| **T5 — Early close** | Incident closes before `validUntil`. | Timely revoke/suspend and readback. |
| **T6 — Leaver** | HRIS emits Leaver mid-active window. | Block personal rights per JML; do not wait for expiry. |
| **T7 — Mover** | Assignment change drops eligibility. | Re-evaluate/terminate or require separate exception. |
| **T8 — Extension approval** | Renewal has risk owner and valid scope. | New approved window within hard cap. |
| **T9 — Extension missing** | Approver unresponsive. | Escalate/expire; no auto-extend. |
| **T10 — Max lifetime** | Total renewals exceed `absoluteDeadline`. | Block/escalate per policy; never silently extend. |
| **T11 — Scope bypass** | Restart another service in the same cluster. | Deny even while emergency role is active. |
| **T12 — IdP outage** | IdP-dependent JIT stops working. | Valid break-glass path can still recover. |
| **T13 — Vault outage** | Recovery credential sits behind offline vault. | Tested fallback plan exists; document risk. |
| **T14 — PAM session** | Lease expires yet SSH/DB session stays open. | Session/action blocked or remediation opened. |
| **T15 — Stale JWT** | Access token has `exp` past grant deadline. | Resource server blocks past window. |
| **T16 — Cached permit** | PDP caches Permit pre-expiry. | Cache does not outlive deadline. |
| **T17 — Clock skew** | Target clock lags. | Enforced within policy tolerance; worst-case lag measured. |
| **T18 — Queue retry** | Activation job retries post-expiry. | No reactivation; idempotent. |
| **T19 — Dynamic group** | Group re-assigns revoked grant. | Source rule fixed; reconciliation detects. |
| **T20 — Workload owner** | Owner becomes Leaver while job remains needed. | Revoke personal access, transfer owner, keep scoped workload. |
| **T21 — Rotation** | Recovery password rotated post-use. | Old credential rejected; new recovery path tested. |
| **T22 — Broken audit** | Log collector offline mid-incident. | Fallback evidence preserved; post-use review, no silent closure. |
| **T23 — Parallel approvals** | Two approvals arrive concurrently. | One valid activation matching version/time. |
| **T24 — Cancellation** | Beneficiary cancels request mid-activation. | Early termination per policy, no stale grants. |

### 25.1. Test Both Positive and Negative Cases

A safe change must prove:
- **Positive:** engineers **can execute exact valid recovery tasks** within the approved window.
- **Negative:** cannot execute actions outside resource, time, or authorized identity bounds.
- **Failure:** dependency outages cause neither system-wide fail-open nor total loss of designed recovery paths.
- **Closure:** post-expiry, actual access dropped—not merely request status reading EXPIRED.

Testing only "can we sign in during an emergency" is **insufficient** to verify the entire lifecycle.

## 26. Auditing, KPIs, and Measuring True Privilege Termination

### 26.1. Suggested KPIs

| KPI | Meaning | What to Avoid |
| --- | --- | --- |
| **Emergency activation count** | Number of emergency privilege uses by service/risk. | High counts do not prove abuse if incidents were real. |
| **Mean/median active duration** | How long grants were truly active. | Using ticket duration instead of active state. |
| **Exposure beyond approved window** | Total time actual permissions remained usable past deadline. | Ignoring stale tokens/sessions. |
| **Early revocation latency** | Time from incident closure/withdrawal until access is blocked. | Recording only the revoke request timestamp. |
| **Verified closure rate** | Percentage of emergency cases with target-denial evidence. | Treating `EXPIRED` as verified. |
| **Extension frequency** | Extensions per incident/identity/role. | Continuous renewals may mask standing privileges. |
| **Unscoped emergency grants** | Grants broader than approved resources/actions. | Checking only role names, ignoring resource policies. |
| **Break-glass readiness** | Have recovery paths been tested under dependency outages? | One online sign-in test is insufficient. |
| **Credential rotation compliance** | Secrets requiring rotation/resealing handled per policy. | Rotation breaking the sole recovery path. |
| **JML forced revocation success** | Mover/Leaver stops emergency access within SLA. | Relying on HRIS events without target readback. |
| **Residual access reappearance** | Revoked privileges re-granted by dynamic groups/jobs. | Checking only at a single point in time. |
| **Independent post-use review** | Qualified reviewer inspected logs/commands. | Collecting logs does not mean anyone reviewed them. |
| **Workload emergency owner coverage** | Non-human grants have clear owner/expiry/service purpose. | Leaving unmanaged because there is no HR employee record. |

### 26.2. Evidence Needed for Closure

A case file should demonstrate:
1. Incident/emergency request and authorization basis.
2. Identity/account binding and real human identity.
3. Approved scope/action/resource and duration.
4. Approval/authority (or pre-approved emergency route).
5. Actual activation/credential/session records.
6. Privileged actions executed.
7. Early close/expiry/Leaver triggers.
8. Deactivation/revocation commands and target responses.
9. Session/token/credential reviews.
10. Target readback or controlled negative tests.
11. Independent post-use review, conclusion, and remediation owner if needed.

**Never log plaintext passwords, private keys, OTPs, full access tokens, or unnecessary sensitive data** in tickets or logs. For shared emergency accounts, preserve user attribution via custody/session/ticket mechanisms.

### 26.3. Do Not Use a Single "COMPLETED" Status Across All Layers

A helpful reporting format:

~~~text
Emergency approval:         APPROVED
Activation lease:           EXPIRED
PAM deactivation:           SUCCEEDED
Target role readback:       REMOVED
SSO/app sessions:           VERIFIED_CLOSED
Access token invalidation:  PENDING
Direct grants:              VERIFIED_ABSENT
Effective privileged action: STILL_ALLOWED
Overall closure:            REMEDIATION_REQUIRED
~~~

**Overall** cannot be `VERIFIED_CLOSED` if an effective action remains allowed past expiry, even when most sub-steps succeeded.

## 27. Anti-Patterns and How to Avoid Them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Granting infinite GlobalAdmin "just in case." | Hard-to-control standing privileged path. | Break-glass custody/monitoring and permission narrowing where feasible. |
| Trusting ticket `expiresAt` means target revoked. | Sessions/tokens may remain usable. | Runtime enforcement + readback. |
| 60-minute token TTL for 15-minute activation without API rechecks. | 45 minutes of residual privileged access. | Bind token expiry or policy revalidation. |
| Making the recovery account depend on the IdP it rescues. | Unable to break glass during outage. | Independent recovery architecture, tested. |
| "PAM timeout allows all requests." | Severe fail-open flaw. | Separate scoped, audited emergency path. |
| Setting durations too short, forcing constant renewals. | Rushed error risk and workarounds. | Match duration to task with extension controls. |
| Extending by editing dates without approval. | Disguised standing privilege. | Versioned request/risk review. |
| User self-approves emergency admin via second account. | SoD failure. | Person identity binding and authority checks. |
| Failing to revoke early when incident closes. | Excess privileges remain usable. | Early termination triggers. |
| Removing only IdP group, leaving local accounts/direct grants. | Alternate admin paths remain. | Grant-path reconciliation. |
| Treating SCIM PATCH as proof sessions closed. | Tokens/sessions continue. | Inspect target runtime state. |
| Client clock determines `now`. | Users alter clocks to stretch privileges. | Trusted server clocks and policies. |
| Caching Permit without TTL cap. | Privileges outlast deadline. | Cache expiry <= remaining lease; invalidation. |
| Expiring mid-recovery transaction without safe-stop. | Data corruption or disruption. | Checkpoints and transaction-safe expiry semantics. |
| Rotating recovery credentials without testing fallback. | Future lockout. | Tested resealing/rotation and redundancy. |
| Forgetting human owners for emergency workloads. | Orphaned privileged identities. | Service owner registry and credential lifecycle. |
| Leaver keeps JIT eligibility because ticket stays open. | Unjustified access remains. | Event-driven JML revocation. |
| Skipping offline monitoring then closing case right away. | Zero accountability. | Independent offline evidence + post-use review. |
| Using one emergency policy to bypass all mandatory laws/SoD. | Core control violation. | Non-waivable rules and compliant recovery paths. |
| Equating 100% expired tickets with 100% revoked. | Misjudging residual exposure. | Measure actual effective-access closure. |

## 28. Emergency Duration Implementation Checklist

### 28.1. Pre-Incident

- [ ] Inventory emergency roles, privileged accounts, and break-glass credentials with owners.
- [ ] Separate normal JIT paths from recovery paths for IdP/PAM outages.
- [ ] Test dependency trees so emergency access works when the rescued component fails.
- [ ] Define `validFrom`, `validUntil`, max activation TTL, and hard deadlines where applicable.
- [ ] Choose durations by impact, scope, task, and revocability.
- [ ] Separate approval validity, lease, session, token/credential, and verification SLAs.
- [ ] Establish approval/SoD routes or policy-aligned emergency pre-authorizations.
- [ ] Never grant GlobalAdmin to every employee by default.
- [ ] Prepare credential custody, MFA/trust, logging, alerts, and independent review.
- [ ] Plan extensions, early termination, and containment.
- [ ] Implement target enforcement and negative boundary tests on time limits.
- [ ] Maintain rotation/resealing procedures that avoid recovery account lockouts.

### 28.2. Upon Activation

- [ ] Verify identity/account and business/incident purpose.
- [ ] Define clear, minimal target/resource/action scope.
- [ ] Revalidate JML, SoD, effective assignments, and current policy.
- [ ] Verify required approvals and control readiness.
- [ ] Ensure grant/credential validity stays within approved bounds.
- [ ] Confirm IdP/SSO/PAM/target logging and correlation IDs where supported.
- [ ] Ensure token audience/scope/session do not exceed emergency privileges.
- [ ] Read back active grants at target and run authorized positive/negative tests.
- [ ] Confirm monitoring receives alerts and the incident owner can terminate early.

### 28.3. Post-Expiry or Early Closure

- [ ] Trigger revocation on `validUntil`, incident closure, Mover/Leaver, or security alerts.
- [ ] Deactivate PAM/JIT, remove groups/roles/direct grants, and revoke delegations.
- [ ] Inspect app sessions, access/refresh tokens, PATs, API keys, and SSH/RDP/DB sessions.
- [ ] Rotate/reseal used credentials per policy while preserving recovery capability.
- [ ] Check dynamic/nested groups and automated re-provisioning.
- [ ] Read back actual target access and run safe negative tests.
- [ ] Complete independent incident/post-use audit with an accountable owner.
- [ ] If incomplete, open `REMEDIATION_REQUIRED`, containment, and SLA.
- [ ] Never mark `VERIFIED_CLOSED` solely because ticket/PAM reads `EXPIRED`.
- [ ] Re-verify emergency readiness post-rotation and update runbooks.

## 29. Self-Check Exercises

### 29.1. Exercise A — Distinguishing Two Deadlines

A JIT role has `validUntil=10:30`, yet the access token has `exp=11:00`. The API checks only signature and `exp`. Do privileges truly end at 10:30? Describe how scoped token TTLs, introspection/revocation, or request-time policy block access.

### 29.2. Exercise B — IdP Outage and Recovery Account

The IdP is offline so PAM login fails. One proposal suggests "opening admin APIs without authentication until systems recover." Assess the risk and design a prepared break-glass path with credential protection, logging, duration limits, and post-incident review.

### 29.3. Exercise C — Repeated Extensions

An engineer requests 30 minutes and extends 12 consecutive times. Why might this represent disguised standing privilege? Propose total duration caps, escalation/approval, and renewal audits.

### 29.4. Exercise D — Early Incident Closure

The ticket closes at 10:20, yet `validUntil=10:45`. Should privileges remain until 10:45? What triggers and readbacks ensure early termination?

### 29.5. Exercise E — Mover/Leaver Mid-Emergency

Lan transfers to Finance or becomes a Leaver during an active privileged session. Why does the HRIS effective date invalidate the basis even though the lease has not expired? List revocation steps across IdP, SCIM, PAM, local accounts, and tokens.

### 29.6. Exercise F — Recovery Workload

A `backup-restore` job uses an infinite static cloud admin key. Design a workload identity and recovery grant with scope, duration, owner, and credential lifecycle; distinguish job rights from human operator rights.

### 29.7. Exercise G — Clock Skew

The PDP uses accurate UTC, the target clock lags three minutes behind, and Permit is cached for 10 minutes. Predict expiry risks and propose clock sync, bounded cache TTL, and boundary tests.

### 29.8. Exercise H — Unterminated Session

PAM shows `EXPIRED`, yet a DB session stays usable and the root credential was checked out. Why can the emergency case not be closed? Explain how to verify session termination, secret rotation, and actual authorization.

### 29.9. Exercise I — Rotation Causing Lockout

Operations rotates the emergency password post-incident yet updates the backup secret vault inaccurately. During the next IdP outage, nobody can sign in. Propose dual-check and rehearsal procedures ensuring old credentials are invalidated while the new recovery path works.

### 29.10. Exercise J — Closure KPIs

A dashboard shows 100% of emergency requests in `EXPIRED` state, yet 8 tokens remain active and 3 direct grants still allow admin access. Why can 100% revocation not be reported? Propose separate KPIs for **approved duration, actual exposure, session/token residue, target readback, and remediation SLA**.

**Key takeaway:** **Emergency access duration** is **a control over actual effective usage**, not just a timestamp on a ticket. Distinguish **request approval, emergency business window, JIT/PAM lease, sessions, access tokens/credentials, and verification deadlines**; bound scope/actions, govern extensions and early termination, protect recovery paths during **IdP/SSO/PAM outages**, and enforce consistently across **RBAC/ABAC PEPs, SCIM/app targets, and every access path**. In **Joiner–Mover–Leaver** IAM, privileges lacking current justification must be **revoked immediately per policy** without waiting for expiry, and closure is complete only once **actual effective access is blocked**, proven by **readback, reconciliation, and audit**.
