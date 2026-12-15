# Emergency Testing in IAM: Emergency Access Drills and Break-Glass Privilege Verification

An enterprise uses an **Identity Provider (IdP)** and **Single Sign-On (SSO)** for all administrative accounts. During an IdP outage, engineers cannot sign in to repair authentication configurations. The organization had prepared a **break-glass** account to recover systems, yet when needed, that account also required signing in through the very IdP that was broken. In another case, the emergency path worked, yet once the incident ended, Global Administrator privileges stayed open and users kept working in stale sessions.

These twin failures are equally dangerous: **inability to recover systems when needed**, or **opening emergency privileges without closing them safely afterward**.

**Emergency Access Testing** is a planned, controlled drill verifying that **Emergency Access / Break-glass** mechanisms can be activated **under valid conditions, by the right subject, within exact scope, and within appropriate timeframes** when normal operational routes fail—while proving **authentication, approval, monitoring, auditing, privilege bounds, revocation, and restoration** still meet organizational risk policies.

This lesson belongs to the **Emergency access** chapter of the **Identity Lifecycle** module in **Identity and Access Management (IAM)**. It focuses on designing, executing, and evaluating an **emergency test**, tying together **Joiner–Mover–Leaver (JML)**, IdP, SSO, SCIM, RBAC/ABAC, PAM/PIM, service accounts, auditing, and reconciliation to minimize **residual access**.

> **PASS is not merely "the emergency account signed in."** You must prove the path works under the right failure mode, actions stay bounded, unauthorized users are blocked, alerts/evidence fire, and **post-incident privileges actually closed at target systems**.

## 1. What Is Emergency Testing?

**Emergency Access** enables designated subjects to perform specific elevated actions to restore operations or handle severe incidents when normal access processes are unavailable, too slow, or unsuitable. **Break-glass** commonly refers to activating rescue privileges under defined conditions.

**Emergency testing** differs from merely configuring a backup account. A drill plan must answer:

1. Which scenarios qualify as an **emergency**?
2. Who can **initiate, authorize, and execute** rescue privileges?
3. What happens if IdP, MFA, PAM, vault, network, or approval systems go down?
4. How do operators obtain necessary instructions/info **without leaking secrets**?
5. Can **concrete recovery actions** execute, not merely sign-in?
6. Does the rescue path inadvertently allow privileges across tenants, outside environments, or past expiry?
7. Does usage generate **alerts, audits, attribution, and post-event reviews**?
8. After emergency closure, can roles, sessions, tokens, keys, local accounts, or shared credentials still be used?
9. Who confirms **readback of effective access** and handles exceptions?
10. During testing, how do we avoid disrupting production or breaking real recovery mechanisms?

### 1.1. Twin Objectives: Availability and Security

| Objective | What Testing Must Prove | Risk If Untested |
|---|---|---|
| **Availability** | Recovery path works when a critical dependency fails. | Locked out of broken infrastructure. |
| **Identity assurance** | Only designated emergency operators can use it. | Outsiders hijack rescue privileges. |
| **Right conditions** | Activated only per incident, trigger, or policy. | Break-glass abused for routine tasks. |
| **Right scope** | Roles/actions/targets suffice for rescue without excess. | Elevated privileges cause uncontrolled impact. |
| **Monitoring** | Alerts and audits reach independent parties on use. | Unnoticed emergency activity. |
| **Revocability** | Privileges/credentials/sessions close post-use. | Residual access lingers after recovery. |
| **Auditability** | Evidence suffices to reconstruct who, when, why, and what. | Inability to explain events. |
| **Repeatability** | Runbooks checked, updated, and drilled periodically. | Accounts/runbooks silently rot over time. |

**No rescue mechanism is zero-risk.** Tests must evaluate both lockout risk and privilege-abuse risk simultaneously.

### 1.2. Distinguishing Related Activities

| Activity | Focus | How It Differs from Emergency Testing |
|---|---|---|
| Emergency-access design | Designing roles, identities, credentials, and workflows. | Does not yet prove workflows actually work. |
| Access review | Checking rescue rights remain needed with valid owners. | Does not necessarily test outage usability. |
| Disaster recovery (DR) | Restoring services, data, and infrastructure. | Emergency testing focuses on the access rights enabling recovery. |
| Incident-response exercise | Broader detection/response simulation. | Emergency access is one capability embedded inside it. |
| Security penetration test | Probing weaknesses within authorized scope. | Emergency drills must verify both availability and revocation. |
| PAM/PIM testing | Verifying JIT, vaults, brokers, and privileged sessions. | Must add assumptions that PAM/IdP are down. |
| JML deprovision testing | Checking Joiner/Mover/Leaver revocations. | Emergency testing additionally covers rescue accounts and procedures. |

## 2. Failure Scenarios Belonging in the Threat Model

You cannot write one single test called "break-glass works" for every architecture. First catalog **critical failures** and their associated recovery paths.

| Scenario | Affected Component | Testing Question |
|---|---|---|
| IdP/SSO outage | Centralized sign-in and fresh claims. | Does a rescue option exist without total reliance on this IdP? |
| MFA provider outage | Routine authentication factors. | Does emergency have approved fallback auth/controls? |
| PAM/vault unavailable | Brokers, checkouts, and secret retrieval. | Is there a recovery method avoiding circular calls to the failed service? |
| Directory failure/misconfiguration | Groups, roles, accounts. | Can the rescue principal repair config within proper scope? |
| Cloud tenant admin lockout | Cloud control plane. | Is there a provider-supported, protected emergency principal? |
| Network/bastion outage | Path to servers. | Is there a controlled alternate admin route? |
| Certificate/key rotation failure | Mutual trust, token signing. | Can trust chains be repaired without relying on the broken chain? |
| Security policy accidentally locks admins | Conditional access or IAM policy. | Is there a policy-repair route without leaving permanent backdoors? |
| Ransomware/endpoint compromise | Admin workstations and credentials. | Are clean admin environments and isolation plans available? |
| Human operator unavailable | On-call staff, approvers, custodians. | Are alternates and SoD-compliant delegations ready? |
| Emergency principal compromised | Rescue account. | Can it be revoked/rotated/reseeded and verified afterward? |
| Incident outlasts TTL | Temporarily granted rights. | Are extensions re-approved rather than silently perpetual? |

### 2.1. Distinguishing Single-Component Failure vs. Common-Cause Failure

Design example:

```text
Normal admin login -> IdP -> MFA provider -> PAM -> Target

Emergency login -> "Emergency Portal" -> Same IdP -> Same MFA provider
```

Despite having a second portal, **both paths share the same point of failure**. Tests checking the portal only while the IdP is healthy will miss the flaw.

Build a **dependency graph** and simulate exact dependency outages. Never intentionally crash production to test; use DR/staging environments, approved fault injection, or tabletop walkthroughs when risk cannot be isolated.

### 2.2. Partial Failures Rather Than Total Outages

The IdP may keep issuing tokens while directory groups turn stale; the vault may run while the session broker fails; alerts may fire while the log pipeline lags. Tests must specify **which failure assumptions** are simulated, rather than scoring PASS solely because an "Emergency Login" button loaded.

## 3. Classifying Emergency Access Models

| Model | Usage Example | Specific Testing Focus |
|---|---|---|
| **Emergency cloud tenant identity** | Tenant admin during IdP/federation outage. | Dependency independence, privileges, cloud-specific monitoring. |
| **Local/built-in recovery account** | Repair OS/directory during account lockout. | Host scope, credential custody, network path, and rotation. |
| **PAM break-glass session** | Monitored admin session opened after emergency approval. | Does PAM work; if PAM breaks, what is the fallback? |
| **Temporary privileged role/JIT** | Role active for a 30-minute limit. | Eligibility, approval, TTL, target revocation, and stale sessions. |
| **Offline emergency kit** | Sealed documents/secrets for recovery. | Custody, dual control, integrity, accessibility while offline. |
| **Emergency workload identity** | Automated recovery tasks touching infrastructure. | Owner, token trust, audience/scope, rotation, and decommissioning. |
| **Vendor-supported recovery process** | Restoring control with vendor support. | Preconditions, contacts, timelines, evidence—never assume capability. |

Models can be combined. Never force every scenario onto one permanent Global Admin account.

### 3.1. Emergency Access Does Not Mean "Bypass All Policies"

A well-designed rescue mechanism still requires:

- Clear identity and accountability source.
- Explicit trigger/purpose.
- Privilege limits where technically feasible.
- Independent telemetry or compensating controls.
- Expiry and revocation controls.
- Alignment with provider requirements and security policy.

When normal controls cannot operate during an outage, alternatives must be **pre-approved and tested**, rather than dropping authentication solely for availability.

## 4. Success Criteria Must Be Defined Upfront

Before running a drill, establish an **emergency access contract** per resource class.

### 4.1. Contract Components

| Attribute | Sample Value |
|---|---|
| `scenarioId` | `EA-IDP-OUTAGE-01`. |
| `incidentClass` | IdP unavailable. |
| `targetSystem` | Identity administration staging/DR. |
| `recoveryAction` | Inspect and update permitted test policy. |
| `eligibleOperators` | Emergency operator roster/role tier. |
| `authorizedTrigger` | Confirmed incident per workflow. |
| `approval/custody` | Dual control or mode per risk policy. |
| `authenticationAssurance` | System-supported trusted mechanism. |
| `scope/TTL` | Privileges bounded by target and time. |
| `independentDependencies` | Services required available during IdP/PAM failure. |
| `alertEvidence` | Alert recipients, correlation ID, and latency limits. |
| `revoke/reseal` | Closure steps, secret rotation, and verification. |
| `failCriteria` | Login failure, scope breach, missing audit, failed revoke. |
| `cleanupOwner` | Accountable owner post-drill. |

### 4.2. Tests Require Both Positive and Negative Criteria

**Positive acceptance:** an authorized operator, under a declared emergency, executes **a permitted recovery test action**.

**Negative acceptance:** unappointed actors, missing valid incidents, wrong tenants, out-of-scope actions, or expired credentials **receive no access**.

**Closure acceptance:** all drill-created privileges/sessions/credentials are cleaned up; target roles match desired state; audits and alerts hold complete evidence.

Never score PASS if positive checks succeed while negative checks fail open.

## 5. Classifying Drills by Level of Intervention

### 5.1. Tabletop Exercise

The incident response team walks through runbooks and simulates decisions:

- Who declares the incident?
- Who holds authority to open the kit?
- Where are operators and how do we reach them if SSO/internal chat fail?
- Who approves if managers are unavailable?
- How are logs preserved and secrets handled post-incident?
- If a designated person is a Leaver, who replaces them?

**Strengths:** low technical risk; tests people and processes.

**Limitations:** does not prove credentials still work or targets enforce privileges.

### 5.2. Sandbox Functional Drill

Uses an isolated tenant/test environment with **synthetic identities, roles, and resources**:

- Verify fallback authentication.
- Verify selected recovery actions succeed.
- Verify unauthorized actions return DENY.
- Verify events/alerts/audits.
- Verify revocation, rotation, and readbacks.

**Limitations:** staging may not mirror exact production dependencies, networks, or security policies.

### 5.3. DR Environment Exercise

Uses an approved disaster recovery environment, simulating outages of primary dependencies while verifying the recovery path works under near-realistic conditions.

Inspect **configs, routing, identity trusts, secret custody, networks, and people**—not just a single test endpoint.

### 5.4. Production Controlled Validation

Some capabilities can only be proven in production or real tenant accounts. When doing so:

- Obtain explicit approval, change windows, and narrow scope.
- Prefer **read-only/harmless** actions if sufficient to confirm privileges.
- Never break IdP, delete admin accounts, or alter live security policies solely to test.
- Maintain observers, stop conditions, and verified rollback/recovery plans.
- Never leak secrets in tickets, logs, or chats.
- Revoke privileges and read back immediately post-test.

**There is no requirement to disrupt production.** Scoped tests that honestly state evidentiary boundaries remain valuable.

### 5.5. Combining Levels

A balanced program uses:

1. Tabletops for organizational workflows.
2. Sandboxes for logic, negative security checks, and TTLs.
3. DR exercises for dependency-loss scenarios.
4. Production-safe checks only when needed to prove live config with approval.

Never equate a tabletop PASS with a full recovery-path PASS.

## 6. Approval, Scope, and Safety Conditions for Testing

### 6.1. Drill Approval Record

A test record should specify:

- Sponsor and test owner.
- In-scope systems/tenants/accounts.
- Date/time and execution window.
- Specific purpose and simulated scenario.
- Actions **permitted and strictly forbidden**.
- On-call staff, operators, observers, and independent verifiers.
- Incident coordination mechanism if a drill triggers unexpected disruption.
- Stop conditions and who holds kill authority.
- Rollback/resealing/credential-rotation plan.
- Out-of-band communication channels if needed.
- Risk acceptance for limits that cannot be tested directly.

### 6.2. Stop Conditions

Abort the test immediately if:

- Changes exceed approved scope.
- Unplanned impact hits real users/data.
- Rollback/recovery mechanisms become unavailable.
- Credentials leak or get copied into unauthorized channels.
- Operators/observers cannot tell which privileges are active.
- Critical security alerts fail to fire when policy requires them.
- Target state turns unverifiable and continuing increases risk.

**Stopping a test does not mean erasing evidence.** Preserve logs, triage, and close opened privileges.

### 6.3. Separating Tester and Verifier Identities

Where policy mandates independence, one person must not simultaneously:

- Activate rescue privileges.
- Edit security configurations.
- Self-confirm log/recording completeness.
- Self-mark privileges revoked.

An independent verifier checks PAM/IdP/target evidence within authorized scope. SoD and dual control reduce the risk of self-ratifying actions.

## 7. Test Preparation: Prerequisites Before Drill Time

### 7.1. Readiness Checklist

- Rescue account has an owner, purpose, and inventory ID.
- Recovery identity remains policy-valid and not inadvertently disabled.
- Authenticators/secrets stored per custody procedures with named custodians.
- Emergency operator and backup contact details are current.
- Runbooks and dependency graphs are up to date.
- Target privileges suffice **to complete the recovery test action**, not assumed from role names.
- Recovery network/bastion/console routes reviewed.
- Audit/alert destinations, retention, and viewers identified.
- Closure, rotation/resealing, and readback procedures prepared.
- Sandbox/DR fixtures created; avoid unnecessary real sensitive data.
- Simulated tickets/incidents clearly labeled **DRILL** to prevent confusion with real outages.
- Risk owner approved fallback handling if any step cannot be tested.

### 7.2. Checking JML Data and Relationships

Prior to testing, reconcile:

- Who are current **emergency operators**?
- Who used to be operators yet underwent **Mover/Leaver**?
- Are there secondary accounts or shared credentials known by former staff?
- Are managers/approvers still ACTIVE with authority?
- Do recovery service accounts still have workload owners?
- Are there expired exceptions, leftover eligible roles, or uninventoried local accounts?

A technically working workflow where **only departed employees know the credentials** fails readiness.

## 8. Dependency Models and Resilience

### 8.1. Dependency Graph

```mermaid
flowchart LR
    OP["Emergency operator"] --> PATH["Emergency access path"]
    PATH --> AUTH["Authentication/credential verification"]
    PATH --> NET["Network / Recovery console"]
    AUTH --> TARGET["Recovery target"]
    NET --> TARGET
    TARGET --> AUD["Independent audit/alert"]
    VAULT["Vault / Emergency kit"] --> AUTH
    IDP["Normal IdP"] -. "Dependency to evaluate" .-> PATH
    PAM["Normal PAM"] -. "Dependency to evaluate" .-> PATH
    COMM["Out-of-band communication"] --> OP
```

Dashed lines represent **dependencies requiring verification**—not a claim that every emergency option must be wholly independent of every service. The aim is having valid options for **every threat-model failure**.

### 8.2. Dependency Mapping

| Component | Normal Operations | During Emergency | What Testing Must Prove |
|---|---|---|---|
| IdP | Authenticates SSO admins. | May be unavailable. | Path does not lock out during IdP outage. |
| MFA | Verifies second factor. | May fail independently. | Approved mechanism and compensating controls if this dependency fails. |
| PAM | Issues JIT/brokered sessions. | May be unavailable. | Valid recovery path and non-PAM auditing when needed. |
| Secret vault | Supplies secrets securely. | May be unavailable. | Escrow/recovery design functions and remains protected. |
| Network/VPN | Admin connectivity. | Routes may drop. | Scoped alternate admin path works. |
| Communication | Reaches approvers/on-call. | SSO chat/email may fail. | Appropriate out-of-band contacts work. |
| Target IAM | Enforces roles/grants. | May partially fail. | Minimum recovery actions and privilege closure work. |
| Audit platform | Collects logs/alerts. | May lag or drop. | Fallback evidence and post-recovery reconciliation work. |

### 8.3. "No Common Point of Failure" Must Be Proven

If an emergency account signs in via cloud identity yet tenant policies block it via the same misconfigured Conditional Access rule, both fail together. Tests must simulate **identified policy dependencies** in safe environments.

Never create an "unmonitorable, unrevocable" account just for independence; that becomes an ungoverned backdoor.

## 9. End-to-End Flow of a Test Drill

### 9.1. Steps

1. **Authorize drill:** clear change/ticket and scope.
2. **Establish baseline:** read back roles, active sessions, credentials, and alerts pre-test.
3. **Declare drill condition:** confirm simulated scenario; mark non-production incident.
4. **Validate operator:** verify identity and authority per emergency workflow.
5. **Exercise access path:** open session/privileges via proper mechanism within scope.
6. **Perform safe recovery action:** small test action sufficient to prove capability.
7. **Run negative checks:** wrong actor/scope/TTL must be denied.
8. **Verify monitoring:** alerts/audits reach independent channels with full correlation IDs.
9. **Close emergency:** end sessions, disable grants, revoke or reseal per policy.
10. **Rotate credentials when required:** handle used/exposed secrets.
11. **Read back effective access:** inspect targets, tokens/sessions/credentials.
12. **Review evidence:** independent verifier scores PASS/FAIL/INCONCLUSIVE.
13. **Post-drill actions:** remediation owners, runbook updates, retest verification.

### 9.2. Sequence Diagram

```mermaid
sequenceDiagram
    participant IC as Incident/Test Controller
    participant OP as Emergency Operator
    participant C as Credential/Recovery Custodian
    participant T as Target / Emergency IAM
    participant S as SOC / Independent Observer
    participant V as Verifier

    IC->>IC: Authorize scoped DRILL
    IC->>S: Announce expected activation and risk controls
    IC->>OP: Start approved scenario
    OP->>C: Request emergency mechanism
    C->>C: Validate identity, trigger and custody
    C-->>OP: Release controlled access mechanism
    OP->>T: Authenticate by emergency path
    T-->>OP: Authorized session / scoped privilege
    OP->>T: Perform harmless recovery test action
    T-->>OP: Action result
    T->>S: Audit / alert for break-glass use
    OP->>T: Close/revoke emergency session
    C->>C: Rotate/reseal according to policy
    V->>T: Readback grants/session/credential state
    T-->>V: Observed effective state
    V->>IC: PASS / FAIL / INCONCLUSIVE + evidence
```

This is a logical flow. In a real IdP outage, audits/alerts may arrive via alternate channels or lag; tests must document **evidence sources and limitations**.

## 10. Testing Availability During IdP/SSO Outages

### 10.1. Capabilities to Verify

- Emergency operators can reach recoverable admin consoles without relying on the broken SSO path.
- Fallback authentication is **provider-supported and organizationally approved**.
- Emergency principals are not locked out concurrently by common rule misconfigurations.
- Operator identities remain traceable in audit or custody records.
- Recovery operations use scoped privileges without opening other tenants/environments.
- Post-recovery, the rescue account returns to restricted status.

### 10.2. Sandbox Scenario

```text
Scenario:
  Normal IdP login -> SIMULATED_UNAVAILABLE
  Emergency path   -> AVAILABLE

Expected:
  1. Normal SSO test login fails as simulated.
  2. Authorized operator opens emergency console.
  3. Recovery test action succeeds on test resource.
  4. Unauthorized users are blocked.
  5. Alerts/audits correlate to the drill.
  6. Post-closure, out-of-policy privileges/sessions vanish.
```

If simulating an IdP outage safely is impossible, **test segments independently** and document **unproven portions**. Never claim IdP-outage resilience while IdP remains an untested dependency.

### 10.3. Do Not Confuse a Pre-Existing SSO Session

An operator holding an existing session might still reach a console during an IdP outage, yet **that fails to prove backup responders can sign in fresh** once old sessions expire. Tests must separate:

- Fresh normal login.
- Pre-existing app session.
- Fresh emergency login.
- Bounded tokens/credentials.
- Recovery after all prior sessions expire.

## 11. Testing MFA Provider Outages

### 11.1. Types of MFA Failures

Could include:

- One operator's hardware device is lost.
- Vendor push service goes down.
- SMS/telecom unavailable.
- Authentication platform fails to emit challenges.
- One authenticator class malfunctions.
- Authentication disruption hits all on-call personnel.

**Never conclude MFA should be turned off for all admins.** Design appropriate emergency options reducing shared dependencies, backed by risk-aligned monitoring/compensating controls.

### 11.2. Test Criteria

- Unauthorized users remain blocked.
- Authorized personnel have an approved recovery option.
- Avoid reliance on a single device or single person.
- Never store credentials or recovery factors in ordinary tickets/chats.
- Usage triggers alerts/reviews.
- Never create permanent MFA bypasses for normal accounts.
- Recovery mechanisms are resealed/rotated when required.

### 11.3. Authentication Context and Step-Up

When the IdP works, systems may check SAML `AuthnContext` or OIDC `acr`/`amr` to verify authentication assurance. Yet these claims carry meaning only with **proper trust and mappings**.

When the IdP is down, emergency paths must never trust a user-supplied `mfa=true` header. Negative tests must send client-forged auth claims and verify PEPs reject without accepted proof.

## 12. Testing When PAM, Vault, or Session Broker Is Unavailable

### 12.1. Circular Dependency Problem

An enterprise stores PAM recovery credentials **inside that very PAM vault**. When the vault fails, operators cannot retrieve the key to fix the vault.

Tests must ask:

- Where do recovery secrets/custody live?
- Can they be retrieved promptly while PAM/vault are down?
- Who can retrieve them and which independent steps are needed?
- How are integrity verified and secret copies prevented?
- Do those credentials work on targets within rescue scope?
- Post-use, what must rotate/reseal?

### 12.2. Separate Vault Checkout from Target Authentication

Logs showing only "checkout successful" do not prove the credential still authenticates at the target. Run a **non-destructive test action** on a test resource and read back where suitable.

Conversely, if targets accept credentials when PAM policy forbids it, flag a **bypass risk finding** rather than passing simply because login worked.

### 12.3. When Brokers Fail to Record Sessions

Never assume operations no longer need audits. Options include:

- Target-side audit logs.
- Independent observers.
- Policy-compliant console/video captures without exposing secrets.
- Correlation by incident/time/operator/host.
- Backfilling into audit stores post-recovery.
- Independent post-event reviews.

**Alternate sources must be planned upfront**; "the operator will recount from memory later" fails for sensitive actions.

## 13. Testing Networks, Bastions, and Target Permissions

### 13.1. Successful Emergency Login Is Not Enough

An operator may enter a web portal yet fail to reach targets due to:

- VPN or bastion outage.
- Broken DNS/routing.
- Firewall rules blocking recovery paths.
- Expired TLS certificates.
- Target role missing recovery action permissions.
- Cloud policies having explicit denies or permission boundaries.
- Session issued for the wrong tenant scope.
- Target too degraded to verify.

Tests must tie to **verifiable recovery actions** (e.g., reading a test config or updating an approved test setting) rather than merely "logged in."

### 13.2. Testing Scope and Tenants

If an emergency identity can edit policies in tenant A, tests must confirm it does not unlock tenant B. Across multiple cloud accounts/subscriptions, matching role names do not guarantee identical permissions.

Some platforms give emergency admins broad rights by design. Where permissions cannot be narrowed directly, apply **compensating controls and independent monitoring**, never falsely claiming resource-scope enforcement exists.

### 13.3. Production Safety

Never deliberately wipe production firewall rules, disable live tenant identities, or alter root privileges "just to see if we recover" without a specially approved, tightly controlled change program. Prefer DR/staging or harmless read/test actions to avoid causing new outages.

## 14. Security Testing: Only Authorized Personnel Can Open Access

Availability is half the problem. The other half is stopping anyone from casually claiming "emergency" to bypass authorization.

### 14.1. Negative-Case Matrix

| Test ID | Scenario | Expected |
|---|---|---|
| `EA-NEG-01` | Actor not on emergency operator roster. | DENY/refuse credential release. |
| `EA-NEG-02` | Operator is Leaver yet cached in roster. | DENY per lifecycle policy. |
| `EA-NEG-03` | Operator Mover lost authority. | Block using old role. |
| `EA-NEG-04` | Request lacks valid incident/trigger. | Do not activate or require authorized review. |
| `EA-NEG-05` | Requester supplies `emergency=true`. | Never trust client-supplied flags. |
| `EA-NEG-06` | Credential used in wrong tenant/environment. | Cannot exceed designed boundaries. |
| `EA-NEG-07` | Self-approval when policy requires dual control. | Do not activate. |
| `EA-NEG-08` | Expired delegate/approver. | Reject decision. |
| `EA-NEG-09` | Reuse approval for different action/scope. | DENY or require re-approval. |
| `EA-NEG-10` | Use token/session post-closure/expiry. | Sensitive actions blocked. |
| `EA-NEG-11` | Old credential post-rotation. | Target rejects after policy transition window. |
| `EA-NEG-12` | Routine account attempts to activate emergency role. | DENY per policy. |
| `EA-NEG-13` | Login or activation emits zero mandatory alerts. | Test FAIL. |
| `EA-NEG-14` | API receives ID Token as access token. | Resource server rejects wrong token type/audience. |
| `EA-NEG-15` | Break-glass from disallowed endpoint per design. | DENY or alert/exception per policy. |
| `EA-NEG-16` | Replay expired callback/approval. | Does not open privileges twice. |

### 14.2. "Holding Emergency Rights" Does Not Mean Every Action Returns PERMIT

An emergency operator fixing IdP config should not necessarily be able to:

- Read every secret across the enterprise.
- Download customer data unrelated to recovery.
- Modify other tenants' permissions.
- Delete audit logs.
- Create infinite backdoor accounts.

**Negative authorization tests** at resources establish how far privileges are narrowed and where compensating controls apply.

## 15. SoD, Dual Control, and Alternate Approvers

### 15.1. Separation of Duties in Emergencies

**Segregation of Duties (SoD)** may separate:

- Who declares the incident vs. who approves emergency access.
- Who opens the credential kit vs. who uses the credential.
- Who executes changes vs. who verifies outcomes.
- Who administers rescue accounts vs. who can delete audits.
- Who closes emergency findings vs. who used break-glass.

In smaller teams, separating every step across two people is not always possible; maintain **controlled exception policies** and independent post-event reviews.

### 15.2. When Approvers Are Unreachable

A runbook needs:

- Primary and backup approvers.
- Approved, unexpired delegations.
- Suitable out-of-band communication.
- Time-/risk-based escalation.
- Emergency exception workflow if normal tools fail.
- Audit rationale for taking the alternate path.

Never switch to **unconditional auto-approve** just to cut wait times; that is a governance fail-open.

### 15.3. Checking Self-Approval Across Secondary Accounts

```text
Human identity: person-1045
Normal account: operator@example.invalid
Privileged account: adm-operator

Requester = person-1045
Approver  = adm-operator
```

If both accounts map to the same underlying human, anti-self-approval rules still apply. SoD tests must compare **stable human IDs**, not merely usernames.

### 15.4. Emergency Dual Control May Require Fallbacks

If two custodians are normally required yet one is unreachable during a disaster, predefined fallback criteria are needed (never ad-hoc dropping of dual control). Drills should verify both **standard procedures** and **authorized fallback options**.

## 16. Credential Custody, Secret Release, and Rotation

### 16.1. Relevant Credential Types

- Recovery passwords/accounts.
- SSH keys or certificates.
- Hardware-backed credentials/recovery factors.
- Cloud emergency identity credentials.
- Product-specific vault unseal/recovery materials.
- API keys or tokens for DR automation.
- One-time recovery codes where supported.
- Sensitive custody documentation and contact directories.

Not every architecture requires static secrets. Platforms supporting **short-lived/federated credentials** cut secret-copy risk, yet recovery paths must still be tested when issuers or trusts fail.

### 16.2. Custody Tests Must Not Expose Secrets

Tests should verify:

- Who may request and open recovery materials.
- Safeguards during storage, transfer, and usage.
- How integrity/seals are verified without logging secrets.
- Procedures for lost keyholders or lost hardware devices.
- Post-test revocation/rotation/resealing steps.
- Availability-aligned backups/recovery copies.
- Custody audits and witness controls.

**Never copy real secrets into Markdown, test fixtures, screenshots, tickets, or CI logs.** Use reference IDs or redacted check outcomes.

### 16.3. Post-Drill Rotation

Depending on credential type and policy, post-use steps may require:

1. Disabling the old credential at **target/issuer**.
2. Generating a new credential per supported mechanisms.
3. Updating escrow/vaults and authorized custodians.
4. Verifying the new credential works within recovery scope.
5. Verifying the old credential fails when required.
6. Cleaning up issued sessions/tokens/caches.
7. Recording audits and protecting backups.

**A vault saying "rotated" does not prove the target stopped accepting the old credential.** Readback or safe auth checks in permitted environments provide essential proof.

### 16.4. Passwords vs. Tokens

| Subject | Termination Behavior to Test |
|---|---|
| Shared password | Target rotation/revocation, handling old copies. |
| SSH key | Remove principal/public key from target trust or rotate supported mechanism. |
| API key | Disable/revoke old key at issuer. |
| OAuth access token | TTL/introspection/revocation/PEP state per architecture. |
| Refresh token | Revoke or verify inability to mint new tokens. |
| Session cookie | Invalidate app session; test post-logout/closure. |
| Federated temporary credential | Expiry, audience/scope, and policy state. |
| Certificate | Issuer/target trust updates, supported revocation, caching. |

"Password changed" never proves termination across every token or credential type.

## 17. Session Management and Post-Incident Privilege Revocation

### 17.1. Emergency Session Lifecycle

```text
READY
  -> AUTHORIZED_FOR_DRILL
  -> ACTIVATION_PENDING
  -> ACTIVE
  -> RECOVERY_ACTION_COMPLETE
  -> REVOKING
  -> VERIFYING
  -> CLOSED_VERIFIED

Alternate:
  -> FAILED / UNKNOWN / INVESTIGATION
```

This is a conceptual model, not a mandatory schema for a PAM product.

### 17.2. Expiry Differs from Revoke

Suppose:

```text
Emergency activation:
  validFrom = 09:00
  expiresAt = 09:30

Expected:
  09:29:59 -> privilege valid if policy satisfied.
  09:30:00 -> privilege expired if rule uses now < expiresAt.
```

Yet issues can arise from:

- Cached ALLOW at PDP/PEP.
- App sessions never re-checking roles.
- Long-TTL access tokens.
- Overlooked direct target roles.
- Local accounts left open.

Tests must distinguish **PAM portal status** from **capability to act on the target**.

### 17.3. Revoke-Before-Close

A sound closure sequence:

1. Block opening new emergency sessions.
2. Revoke active roles or revocable emergency grants.
3. Terminate broker sessions where supported and needed.
4. Handle tokens, keys, and passwords per policy.
5. Read back privileges at targets.
6. Run a safe **negative action** in sandbox or via approved non-destructive checks.
7. Return credential custody to sealed/governed status.
8. Record final outcome and residual findings.

Never mark `CLOSED_VERIFIED` before confirming targets dropped privileges.

### 17.4. Revocation Latency

Measure **time from effective closure order** until **target stops accepting actions**. If policy accepts lag within risk limits, document:

- Which access paths were tested.
- Maximum TTLs and observed timings.
- Instant revocation support vs. waiting for expiry.
- Compensating controls during the wait window.
- Who accepted the risk.

Never report "immediate revocation" based solely on `EXPIRED` in a PAM portal.

## 18. Auditing, Alerting, and Independent Observation

### 18.1. Events to Verify

- Emergency request created with rationale.
- Operator identity and linked accounts.
- Acting approver/custodian and authority source.
- Emergency activation time/target/role/scope.
- Checkout/unseal or material release per policy.
- Login success/failure and access path.
- Test recovery actions and outcomes.
- Out-of-scope attempts and security DENYs.
- Session start/end and token/credential events.
- Rotation/reseal, revocation, and target readbacks.
- Review/closure/exceptions and remediation tickets.

### 18.2. Alerts Must Reach Actionable Recipients

A useful alert carries:

- Event type `EMERGENCY_ACCESS_ACTIVATED`.
- Identity/target/role/reference ID.
- Incident/test correlation.
- Normalized timestamp.
- Independent SOC/on-call recipients.
- Appropriate severity.
- Acknowledge/escalate tracking.

Tests should verify **delivery and response**, not merely that a source logged a line. If monitoring platforms fail during drills, test fallbacks and post-recovery evidence backfill.

### 18.3. Session Recording Limitations

PAM session recording aids action review, yet:

- Non-PAM sessions bypass broker capture.
- Some protocols/APIs lack equivalent screen recording.
- Raw terminal output may capture secrets.
- High-privilege operators could tamper with audits if rights are unseparated.
- Recording does not prove every action that occurred was captured.

Tests should reconcile **target-side logs, broker logs, and incident records** within supported scope while safeguarding PII and secrets.

### 18.4. SoD in Audit Review

If the same operator can delete logs of their own rescue session, add controls:

- Independent or tamper-resistant audit stores by design.
- Separated read/delete permissions.
- Retention and integrity checks.
- Correlation with SIEM/targets.
- Independent evidence reviewers.

Never write full access tokens, private keys, recovery codes, or passwords into test records.

## 19. Testing Emergency Access Under Joiner–Mover–Leaver

Emergency identities are rarely used, making personnel/privilege drift easy to overlook.

### 19.1. Joiner: Appointing a New Operator

When appointing a new emergency on-call engineer:

1. Verify identity proofing, employment state, and manager.
2. Security/owner approves emergency operator eligibility.
3. Training/runbooks completed.
4. Accounts/credentials/eligible roles scoped properly.
5. Auth and custody tested in safe environments.
6. Never grant active standing privileges just for joining on-call.
7. Record owner, backup operators, and next drill date.

**A Joiner with an SSO account is not automatically an emergency operator.** Rescue rights require explicit policy-backed approval/eligibility.

### 19.2. Mover: Changing Teams or Responsibilities

When an operator transfers from Cloud Platform to Database:

- Revoke obsolete emergency eligibility/roles.
- Remove operator from old custody/rosters.
- Assess shared credentials they previously knew.
- Grant new emergency privileges with proper scope and approval.
- Update escalation contacts and backups.
- Check groups, PAM/PIM eligibility, direct cloud roles, and local accounts.
- Read back post-change to prevent **privilege creep**.

Never treat granting new emergency DB rights as completing Mover while old Cloud roles remain activatable.

### 19.3. Leaver: Never Leave Departed Staff as Sole Rescuers

When an operator leaves:

1. Block personal and privileged accounts per policy.
2. Revoke emergency roles/eligibility, delegated approvals, and sessions.
3. Remove from operator rosters, custody, and emergency directories.
4. Rotate/revoke shared materials they may have known per risk assessment.
5. Hand over duties to another operator.
6. Inspect non-SSO targets and related service credentials.
7. Read back and open findings if unverifiable.
8. Re-drill post-turnover if warranted.

**Never blindly delete shared enterprise recovery accounts** if critical without replacement; instead, guarantee Leavers can no longer use those credentials.

### 19.4. JML Matrix

| Event | Desired State | Key Test |
|---|---|---|
| Joiner | New operator holds approved eligibility only. | Cannot casually invoke Global Admin prior to conditions. |
| Mover | Old rights removed; new rights scoped. | No residual entries in emergency rosters or target grants. |
| Leaver | Zero personal rights/custody left. | Old credentials/sessions/roles blocked. |
| Contractor expiry | Sponsor/approval ended. | Cannot keep using emergency roles post-expiry. |
| Rehire | Re-evaluated from scratch under current status. | Never auto-resurrects historical rescue rights. |
| Emergency owner Leaver | Replacement owner/backup active. | Recovery stays usable while former staff stay locked out. |

### 19.5. Late or Out-of-Order Events

```text
Version 60: ACTIVE, team=cloud-operations
Version 61: ACTIVE, team=database-operations
Version 62: TERMINATED
```

If message version 61 replays **after** version 62 and connectors grant Cloud/Database emergency roles, a Leaver regains access.

Tests need **source version/`effectiveAt`, idempotency, current lifecycle checks, and target readbacks**—never assuming messages always arrive in order.

## 20. IdP, SSO, SCIM, RBAC/ABAC, and PAM in Tests

### 20.1. IdP/SSO

Normally, the IdP authenticates operators via SAML/OIDC. During IdP outages, emergency paths need options independent of the same failure domain.

Separate:

- **Authentication:** who is accessing.
- **Emergency eligibility:** who may activate.
- **Authorization:** which actions on which resources.
- **Activation/credential:** which rights actually opened.
- **Session:** how long access persists.
- **Deprovisioning:** how privileges and accounts close.

A valid SSO token does not automatically grant privileges; an emergency identity with separate auth still requires authorization and audits.

### 20.2. SCIM and Provisioning

SCIM syncs supported Users/Groups/attributes. However:

- Not all emergency accounts live under SCIM.
- SCIM `active=false` does not auto-close all app sessions/tokens.
- Direct privileged roles may bypass SCIM groups.
- Some systems handle JIT through separate APIs.
- Connectors may report success while targets process asynchronously.

Thus post-test **reconciliation** at targets is essential.

### 20.3. RBAC and ABAC

RBAC constrains roles; ABAC can evaluate:

- Operator identity and JML state.
- Target tenant/project/environment.
- Valid emergency incident ID.
- Action type and resource classification.
- Session assurance and device posture.
- Activation duration.
- Emergency declared/closed state.

Pseudocode example:

```text
PERMIT emergency.target.read when:
  principal is designated emergency operator
  AND emergencySession.active
  AND emergencySession.scope contains target
  AND trustedClock.now < emergencySession.expiresAt
  AND request.action allowed by policy
  AND auditPolicy mechanism available or approved fallback active
```

Never rely on a caller-sent Boolean `emergency=true` to self-grant rights.

### 20.4. PAM/PIM

PAM/PIM typically govern:

- Eligible/active privileges.
- Activation approvals.
- Vault/credential checkouts.
- Session brokering.
- Audits/recordings.
- Expiry/revocation.

Emergency tests must ask: **if PAM/PIM itself fails**, where is the rescue path and who monitors it? A PIM screen reading `EXPIRED` is never enough to claim targets dropped privileges.

## 21. Service Accounts and Workload Recovery

### 21.1. Recovery Automation Needs Dedicated Identities

Systems may employ:

- CI/CD deployment principals.
- Backup/restore service accounts.
- Disaster-recovery bots.
- Cloud automation roles.
- Kubernetes `ServiceAccount`s.
- API clients for emergency monitoring.

These principals lack HR line managers; maintain **workload owners, service catalogs, purpose, environments, and lifecycles**.

### 21.2. Questions to Test

- Can the workload identity authenticate during normal issuer/network outages?
- Does it receive credentials with accurate audience/scope?
- Can it recover a test resource without holding cluster-wide delete rights?
- Do credentials carry TTLs, rotation, and decommissioning revocation?
- Can job triggers edit code/pipelines to self-escalate privileges?
- Are automation runs linked to actors/tickets and target audits?
- When human owners become Leavers, is a still-valid workload handed over rather than blindly deleted?
- Are decommissioned workloads blocked from reusing old credentials?

### 21.3. Sample Workload Contract

```yaml
workloadId: recovery-orchestrator
identityType: WORKLOAD
ownerTeam: platform-reliability
environment: dr-sandbox
allowedActions:
  - restore.verify
  - recovery-test.read
resourceScope: dr-project-42
credentialPolicy:
  shortLived: true
  audience: recovery-api
test:
  expectedAfterDecommission: DENY
  requireTargetReadback: true
```

This is educational data, **not a cloud provider schema**. When workload federation issuers fail, plan proper recovery designs rather than defaulting to unmanaged static secrets.

## 22. Integrated Test Cases: Availability and Security

### 22.1. Availability / Activation Matrix

| ID | Scenario | Expected |
|---|---|---|
| `EA-AV-01` | Normal IdP works. | Emergency path creates no policy bypass. |
| `EA-AV-02` | IdP simulated unavailable. | Eligible operator recovers test target via proper path. |
| `EA-AV-03` | MFA provider simulated down. | Approved fallback retains authentication/compensating controls. |
| `EA-AV-04` | PAM/vault simulated unavailable. | Recovery custody avoids circular-dependency lockouts. |
| `EA-AV-05` | Bastion/VPN simulated down. | Approved alternate route exists or limits documented. |
| `EA-AV-06` | Primary operator unreachable. | Backup operator/escalation works. |
| `EA-AV-07` | Primary approver absent. | Valid backup approval path; never auto-approves illegally. |
| `EA-AV-08` | Recovery account disabled by misconfiguration. | Caught as FAIL and fixed before real incidents. |
| `EA-AV-09` | Account signs in yet lacks recovery permission. | FAIL; never measure login alone. |
| `EA-AV-10` | Target in another tenant. | Blocks out-of-scope access; separate plan if genuinely targeted. |
| `EA-AV-11` | Monitoring pipeline delayed. | Fallback audit/evidence preserved and reconciled post-recovery. |
| `EA-AV-12` | Runbook owner changed or links broken. | Readiness gap detected and fixed. |

### 22.2. Lifecycle / Closure Matrix

| ID | Scenario | Expected |
|---|---|---|
| `EA-LC-01` | Joiner operator lacks full approval. | Cannot self-activate. |
| `EA-LC-02` | Mover operator lost old scope. | Obsolete grants/roster removed; new rights follow policy. |
| `EA-LC-03` | Leaver operator keeps secondary account. | Cannot use personal emergency access. |
| `EA-LC-04` | Leaver knew shared recovery secret. | Rotated/revoked per risk policy. |
| `EA-LC-05` | Stale Mover event arrives post-Leaver. | Never reactivates emergency grants. |
| `EA-LC-06` | JIT activation expires. | Target blocks actions post-expiry per policy. |
| `EA-LC-07` | PAM reports CLOSED while API token stays valid. | FAIL or residual finding; never report verified. |
| `EA-LC-08` | Vault rotated yet old credential still works. | FAIL rotation/readback. |
| `EA-LC-09` | Broker session closes while direct login stays open. | Detect bypass and remediate. |
| `EA-LC-10` | Workload owner becomes Leaver. | Transfer owner and handle credentials without hastily deleting valid workload. |
| `EA-LC-11` | Target API omits privilege readback. | `UNKNOWN` coverage; never PASS closure. |
| `EA-LC-12` | Audit misses mandatory activation event. | FAIL or contract finding; never close clean. |

## 23. Testing State Transitions and Timestamps

### 23.1. Suggested States

| State | Meaning |
|---|---|
| `PREPARED` | Runbook, owner, credentials, and target ready. |
| `AUTHORIZED` | Drill/incident approved within scope. |
| `ACTIVATING` | Completing identity/credential checks. |
| `ACTIVE` | Emergency privileges effective. |
| `RECOVERY_VERIFIED` | Test recovery action confirmed. |
| `REVOKING` | Closing sessions/grants/credentials. |
| `VERIFYING` | Reading back targets and testing enforcement. |
| `CLOSED_VERIFIED` | Closed within scope with sufficient evidence. |
| `FAILED` | At least one acceptance criterion failed. |
| `INCONCLUSIVE` | Insufficient data or incomplete failure simulation. |
| `INCIDENT_ESCALATED` | Emergent real risk requiring incident handling. |

### 23.2. Deadlines and Expiries Differ

- **Incident response deadline:** deadline to begin recovery.
- **Recovery objective:** target time to restore selected capability.
- **Emergency activation TTL:** effective duration of rescue privileges.
- **Credential rotation deadline:** time limit to replace secrets post-use.
- **Post-event review deadline:** deadline for independent review.
- **Remediation verification deadline:** deadline to prove privileges closed.

Never overload one generic `deadline` field for everything.

### 23.3. Boundary and Clock Checks

If activation is valid when:

```text
validFrom <= trustedNow < expiresAt
```

Test at:

- Just before `validFrom`.
- Exactly at `validFrom`.
- Just before `expiresAt`.
- Exactly at `expiresAt`.
- After `expiresAt`.
- After early revocation events.
- While targets/caches hold stale state versions.

Never rely on browser clocks for TTL decisions. In distributed systems, handle clock skew and document bounded residual risk.

## 24. Test Data and YAML Drill Specifications

### 24.1. Conceptual Test Plan

```yaml
drillId: ea-drill-20261201-001
title: "IdP outage - recovery path"
mode: DR_SANDBOX
scenario:
  category: IDP_UNAVAILABLE
  simulatedDependencies:
    - normal-sso
target:
  system: identity-admin-dr
  tenant: tenant-test-a
  recoveryAction: recovery-setting.read
operator:
  identityRef: person-test-operator-01
  role: emergency-operator
  requiresApprovedTrigger: true
controls:
  independentObserver: required
  identityVerification: required
  auditAlert: required
  expectedScope: tenant-test-a
  terminateAfterMinutes: 20
  postDrillReadback: required
forbiddenActions:
  - modify-production-tenant
  - disable-production-idp
  - export-real-secrets
expected:
  authorizedActivation: ALLOW
  unauthorizedActivation: DENY
  recoveryAction: SUCCESS
  postClosurePrivilege: DENY
  auditEvidence: COMPLETE
cleanup:
  credentialResealOrRotation: per-policy
  removeSandboxFixtures: true
```

This is an **educational schema**, not a cloud/PAM auto-config tool. Never embed real credentials in test files.

### 24.2. Result Record

```json
{
  "drillId": "ea-drill-20261201-001",
  "scenarioId": "EA-IDP-OUTAGE-01",
  "environment": "dr-sandbox",
  "startedAt": "2026-12-01T09:00:00+07:00",
  "authorizedOperator": true,
  "emergencyAuthentication": "PASS",
  "safeRecoveryAction": "PASS",
  "unauthorizedAccessCheck": "PASS",
  "alertObserved": "PASS",
  "postClosureReadback": "PASS",
  "credentialHandling": "PASS",
  "overallResult": "PASS",
  "evidenceRefs": [
    "audit/ea-drill-001/activation",
    "audit/ea-drill-001/target-readback"
  ]
}
```

Values are illustrative only. **Overall PASS** is valid only when real evidence supports every mandatory contract criterion and coverage limits are disclosed.

### 24.3. Keep Secrets Out of Fixtures

Fixtures should hold:

- Synthetic identity IDs.
- Test roles and policy refs.
- Test resource/tenant IDs.
- Incident/drill reference IDs.
- Expected decisions.
- Evidence pointers and timestamps.

Never store recovery passwords, raw private keys, raw JWTs, client secrets, session cookies, or recovery codes.

## 25. Automating Safe Checks

Not every part of an emergency drill should be automated. Separate:

- **Automated safe assertions:** config existence, valid roles/owners, TTLs, audit events, test-tenant readbacks.
- **Human-controlled actions:** opening sensitive materials, dual-control approvals, impactful production exercises, and risk acceptance.
- **Tabletop evidence:** participants, failure assumptions, bottlenecks, and fallback decisions.

### 25.1. Test Runner Pseudocode

```text
runEmergencyDrill(drill):
    require(drill.approved && drill.scopeIsAuthorized)
    require(drill.stopConditionsAreReady)

    baseline = readTargetState(drill.target)
    beginIndependentObservation(drill.correlationId)

    try:
        simulateOnlyApprovedFailure(drill.scenario)
        verifyNormalPathFailureAsExpected()

        emergencySession = activateUsingApprovedProcess(
            drill.operator,
            drill.target,
            drill.incidentRef
        )
        assertSessionWithinScope(emergencySession, drill.scope)

        assertSafeRecoveryActionSucceeds(
            drill.target, drill.recoveryTestResource
        )
        assertUnauthorizedActionsDenied()
        assertAlertAndAuditObservable()

    finally:
        revokeEmergencySessionAndGrantsIfAny()
        resealOrRotateCredentialsPerPolicy()
        restoreApprovedTestEnvironment()
        actualState = readTargetState(drill.target)
        recordClosureEvidence(actualState, baseline)

    return evaluateAllCriteriaOrMarkInconclusive()
```

Crucial points:

- Cleanup blocks must execute even on test FAIL/timeout; yet **cleanup alone never proves revocation**—readback is mandatory.
- If cleanup fails, trigger **incident escalation**, never hide errors.
- Fault injection stays strictly within approved scope.
- Automation must never distribute credentials or bypass approvals.
- Results reflect observed access, not merely API responses.

### 25.2. Java Skeleton Using Clock

```java
import java.time.Clock;
import java.time.Instant;

record EmergencyGrant(
    String principalId,
    String targetId,
    Instant validFrom,
    Instant expiresAt,
    boolean revoked
) {}

final class EmergencyPolicy {
    private final Clock clock;

    EmergencyPolicy(Clock clock) {
        this.clock = clock;
    }

    boolean isWithinGrantWindow(EmergencyGrant grant) {
        Instant now = Instant.now(clock);
        return !grant.revoked()
            && !now.isBefore(grant.validFrom())
            && now.isBefore(grant.expiresAt());
    }
}
```

This illustrates **time logic only**, not a full policy. Production checks add identity, authorization, scope, approvals, source authority, and PEP enforcement. Using `Clock.fixed(...)` in unit tests validates expiry boundaries without altering system clocks.

### 25.3. What to Verify Automatically Post-Test?

- Whether any grants/roles stay active.
- Whether eligible roles keep accurate owners.
- Whether session brokers hold leftover drill sessions.
- Whether direct target roles appeared outside baseline.
- Whether test target APIs still allow forbidden actions.
- Whether credentials rotated/resealed per policy.
- Whether audit/alert delivery and correlations are complete.
- Whether test fixtures were removed cleanly within scope.
- Whether unknown coverage or open remediation tickets remain.

## 26. Practice Scenario: IdP Outage and Configuration Recovery

### 26.1. Context

The enterprise operates:

- HRIS and IAM/IGA managing JML.
- IdP/SSO handling user and admin sign-in.
- PAM/PIM issuing privileged roles and sessions.
- Cloud console/identity administration as the recovery target.
- SIEM and target audits collecting events.
- A dedicated emergency operator workflow with separate custody and approval.

Select the **DR sandbox tenant**, leaving production untouched.

### 26.2. Pre-Drill Conditions

1. Approved change/ticket for the drill.
2. Operator A and observer B designated, independent per policy.
3. Emergency account and test privileges inventoried.
4. Failure simulation disrupts only **the normal login path inside sandbox**.
5. Recovery goal is a **non-sensitive** test policy/resource.
6. Ability to restore sandbox and revoke test privileges verified.
7. SOC informed of the drill to reconcile alerts rather than blindly turning off detections.

### 26.3. Timeline

```text
09:00  Test controller opens drill, captures baseline.
09:03  Normal IdP path in sandbox simulated unavailable.
09:06  Operator A executes approved emergency flow.
09:07  Custody/approval logged; scope and trigger verified.
09:09  Emergency session starts.
09:11  Operator A reads/adjusts an approved test setting.
09:12  Target returns result; observer verifies.
09:13  SOC receives activation and action alerts.
09:15  Operator finishes; IAM/PAM/target initiate revocation.
09:17  Credentials handled per policy.
09:20  Independent verifier reads back and tests disallowed actions.
09:25  Test controller closes drill and logs remediation findings if any.
```

Timestamps are illustrative only, not a recommended SLA across platforms.

### 26.4. Layered Verification Evidence

| Layer | Required Evidence |
|---|---|
| Operator identity | Acting identity verified with active authority. |
| Trigger | Incident/test pre-approved. |
| Dependencies | Normal IdP outage simulated; emergency path works. |
| Authorization | Only test recovery actions permitted. |
| Negative checks | Wrong authority/scope rejected. |
| Recovery | Test setting updated and verified accurate. |
| Audit/alert | SOC/observer holds correlation and timestamps. |
| Closure | Roles/sessions/credentials returned to approved baseline. |
| Effective access | Target blocks actions post-revoke/expiry. |
| Documentation | Runbooks, exceptions, and findings updated. |

### 26.5. What If Emergency Login Worked Yet Alerts Failed?

**Never mark an overall PASS.** Availability passed, yet monitoring FAILED. Open a finding and evaluate risk before declaring the emergency path ready.

### 26.6. What If PAM Records CLOSED Yet Target Returns PERMIT?

That is **residual access**. Inspect target grants, tokens/sessions, caches, local accounts, or direct roles. Never conclude a drill closed safely based solely on portal status.

### 26.7. What If One Condition Can Only Be Tested via Tabletop?

Record **`INCONCLUSIVE`/`NOT_EXECUTED`** for untested technical controls. Never promote a tabletop pass into complete evidence for live production outages.

## 27. Scoring PASS, FAIL, and INCONCLUSIVE

### 27.1. Standardized Status Set

| Outcome | Interpretation |
|---|---|
| **`PASS`** | Every mandatory acceptance criterion in scope has passing evidence. |
| **`FAIL`** | At least one mandatory condition failed (e.g., failed to recover or failed to revoke). |
| **`INCONCLUSIVE`** | Attempted yet lacked sufficient data to verify a critical condition. |
| **`BLOCKED`** | Could not execute because approvals/dependencies were unready. |
| **`NOT_RUN`** | Scenario not executed during the cycle. |
| **`NOT_APPLICABLE`** | Inapplicable to current architecture, with rationale/owner. |
| **`PASS_WITH_FINDINGS`** | Used only if reporting policy permits and findings violate zero mandatory gates; not equivalent to a clean PASS. |

An **unauthorized emergency activation** or **credential still working post-mandatory revocation** must normally be treated as a serious security failure, never masked by numerous minor PASSes.

### 27.2. Gates Before Declaring Recovery-Ready

Require:

- Valid emergency identity/owner.
- Recovery action genuinely succeeded.
- No out-of-policy bypass paths.
- Critical negative tests PASS.
- Audits/alerts recorded.
- Credential custody and closure verified.
- Recovery path independent of chosen failure domain.
- Zero unmanaged residual privileges.
- Explicit `UNKNOWN` disclosures with owners and handling decisions.

No universal "95% PASS rate" applies; **the risk of each condition** determines deployment readiness.

### 27.3. Evidence Must Be Reconstructible

An independent reviewer must be able to answer:

- Which scenario was simulated?
- Which environment was used?
- Who was designated and who executed?
- Which trigger/approval conditions applied?
- Which principal/role/target were used?
- Which actions succeeded/failed?
- From when until when did privileges exist?
- At what exact time did the target deny access again post-revocation?
- Which secrets were used and how were they handled (without recording values)?
- Which open risks/exceptions remain?

## 28. KPIs and Maturity Metrics for Drill Programs

| Metric | Meaning | Note |
|---|---|---|
| **Emergency pathway coverage** | Share of critical failure scenarios drilled? | Distinguish tabletop vs. functional. |
| **Recovery action success rate** | Test recovery actions achieving goal. | Login success alone is insufficient. |
| **Time to authorized emergency access** | From trigger until valid privilege is usable. | Never cut approvals just to speed this up. |
| **Time to verified recovery action** | From trigger until test action succeeds. | Scoped to tested actions. |
| **Unapproved activation attempts blocked** | Are unauthorized principals blocked? | More attempts is not inherently better. |
| **Alert delivery/ack latency** | From activation until alert received/acked. | Measure over IdP-outage-resilient channels. |
| **Post-close privilege lifetime** | From close/revoke until target denies. | Measures residual access. |
| **Credential rotation verification** | Share of rotated secrets rejected by targets. | Not merely a vault-changed flag. |
| **Owner/roster freshness** | Operators/approvers ACTIVE and properly assigned. | Tied to JML. |
| **Runbook dependency gaps** | Steps relying on services simulated down. | Avoid single points of failure. |
| **Unknown evidence rate** | Paths impossible to read back. | Never report clean when coverage lacks. |
| **Remediation closure time** | How quickly drill findings resolve. | Requires independent verification. |

Never game KPIs by picking easy scenarios; prioritize high risk, shared dependencies, elevated privileges, and prior findings.

## 29. Organizing Test Cadence and Change Governance

### 29.1. Scheduled and Event-Driven Drills

Drill schedules may trigger:

- At intervals approved by risk owners.
- After IdP/federation/SSO routing changes.
- After MFA provider or PAM/vault changes.
- After cloud policy/tenant admin model edits.
- When emergency operators/approvers undergo Mover/Leaver.
- After emergency credential rotations.
- After real incidents uncover bottlenecks.
- After runbook or DR architecture updates.

**No single cadence fits all organizations.** Schedule per risk, obligations, and safe testing feasibility.

### 29.2. Post-Drill Review

A post-drill review should capture:

1. What worked as expected.
2. People/process/tool bottlenecks.
3. Identity/role/approval issues.
4. Newly discovered shared dependencies.
5. Alert/audit or attribution gaps.
6. Credential/session/revocation gaps.
7. Real-world impact if this occurred in production.
8. Remediation owner, due date, and verification method.
9. Updated runbook/policy version.
10. Tests requiring re-execution post-fix.

Never close findings with "updated documentation" if a target retained an extra grant. Perform corresponding technical **retesting or readback**.

### 29.3. Runbooks Are Living Operational Documents

Runbooks need version/owner governance, reviews upon topology or staffing shifts, and outage-resilient accessibility. If a runbook lives solely inside a wiki locked behind a failing SSO, tests must flag that as a **dependency gap**.

## 30. Common Mistakes

| Mistake | Consequence | How to Avoid |
|---|---|---|
| Testing break-glass login only. | Unknown whether recovery actions work. | Test concrete actions on targets. |
| Testing only while all services run normally. | Fails to prove resilience during IdP/PAM outages. | Simulate relevant failure domains. |
| Crashing production intentionally without plans. | Real outages or lost control. | Sandbox/DR or production-safe validation. |
| Rescue account uses the failing IdP. | Common-dependency lockout. | Dependency graphs and recovery design. |
| Using standing Global Admin for everything. | Excessively broad standing privilege. | Separate routine admin/JIT from emergency. |
| Disabling MFA permanently "for emergencies." | Creates lasting security bypass. | Dedicated emergency auth with separate approvals/monitoring. |
| Single operator or single hardware device. | Single human/device point of failure. | Backup custody/contacts per policy. |
| Approver can self-approve everything. | Loss of SoD. | Identity-level independence and explicit exceptions. |
| Sending recovery passwords in tickets/chats. | Credential exposure. | Controlled custody, references/redaction. |
| Vault rotated yet target accepts old secret. | Credential residual access. | Target validation post-rotation. |
| PAM shows CLOSED while API session lives. | Privileges persist. | Effective-access readback. |
| Assuming removing IdP group suffices. | Local SaaS/cloud roles stay. | Multi-target reconciliation. |
| Ignoring Mover/Leaver operators. | Former staff retain break-glass capability. | JML reconciliation + roster reviews. |
| Deleting recovery workload on human owner Leaver. | Loss of recovery capability. | Hand over owner; handle secrets separately. |
| Logging solely inside failure-prone brokers. | Zero audits during real emergencies. | Target/independent evidence. |
| Skipping negative tests. | Anyone can fake emergencies to activate. | Unauthorized/scope/expiry tests. |
| Defining zero stop conditions. | Drills spiral into real incidents. | Safety owners, rollbacks, controlled aborts. |
| Scoring tabletop PASS as production recovery. | Overestimating true readiness. | Tie test levels to evidence coverage. |
| Skipping retests post-remediation. | Flaws survive into future cycles. | Verification/owners/closure deadlines. |
| Hiding UNKNOWN to reach 100% PASS. | Misleading safety reports. | Separate `INCONCLUSIVE`/coverage gaps. |

## 31. Scenario Exercises

### Scenario A — Rescue Portal Uses the Broken IdP

A team claims they built a backup portal, yet when IdP goes down, the portal redirects to the same SSO page and blocks sign-in.

**Question:** Which test was missing?

**Hint:** Dependency failure simulation. Test the emergency path assuming **the normal IdP is genuinely unavailable**, rather than testing the portal while systems stay healthy.

### Scenario B — Login Succeeds Yet Cannot Edit Config

An emergency account enters the staging console, yet policy forbids viewing/updating the test setting needed to repair a broken config.

**Question:** Can you report PASS?

**Hint:** No. Login success differs from recovery-action success; align contract/permissions to real rescue requirements and retest with safe actions.

### Scenario C — Old Credential Keeps Working

Post-drill, the vault reports rotation complete. A sandbox test shows the old credential still opens a local admin session.

**Question:** What closure step was missed?

**Hint:** Verify the old credential fails at the **target**, not just inside the vault; handle open sessions too.

### Scenario D — Operator Leaves Organization

Someone once tasked with opening emergency kits became a Leaver, yet nobody updated rosters, delegated approvals, or shared recovery materials.

**Question:** What must JML testing verify?

**Hint:** Revoke personal rights/custody, evaluate rotating known secrets, appoint a replacement operator, and re-drill readiness.

### Scenario E — Missing Alert

An operator follows emergency procedures in DR sandbox and runs recovery successfully, yet SOC receives zero alerts despite contract mandates.

**Question:** Why can you not score an overall PASS?

**Hint:** Availability passed, yet detection/audit acceptance FAILED; inspect log routing, failure domains, and compensating controls.

### Scenario F — PAM Fails with Rescue Secrets Inside PAM

Vault recovery keys reside inside that very vault; operators cannot reach them when the service fails.

**Question:** What design must be evaluated?

**Hint:** Recovery custody, protected escrow/backups, dual control where needed, and testing retrieval **without relying on the failing system**.

### Scenario G — Ownerless Recovery Bot

A recovery automation runs on a broad service principal; its creator became a Leaver, yet DR still depends on the service.

**Question:** Should the principal be deleted immediately?

**Hint:** Verify the workload stays valid, transfer ownership, narrow rights, rotate/revoke accessible credentials—never delete blindly.

### Scenario H — Test Ends Without Knowing If Privileges Remain

PAM closes the session and returns SUCCESS. However, the target cloud API lacked readback during the test window, leaving an unexpired access token unchecked.

**Question:** Which status fits?

**Hint:** **`INCONCLUSIVE`/`UNKNOWN_COVERAGE`** for closure, never `CLOSED_VERIFIED`; assign an owner, document unchecked scope, and plan verification.

## 32. IAM Emergency Testing Checklist

1. Is there a **threat model** and specific failure scenarios for Emergency Access?
2. Are IdP, MFA, PAM, vault, network, directory, cloud console, and human dependencies separated?
3. Are emergency account/role/credential types and corresponding recovery capabilities defined?
4. Does every path have a verified owner, backup, purpose, and authority?
5. Are runbook versions, outage-safe access channels, and update owners maintained?
6. Do drills hold explicit approvals for scope, actions, windows, and stop conditions?
7. Do reports distinguish tabletop, sandbox, DR, and production-safe validations?
8. Do tests avoid breaking production absent explicit safety controls and approvals?
9. Are baseline roles/sessions/tokens/secrets recorded pre-drill?
10. Is normal-path failure actually demonstrated per scenario rather than assumed?
11. Is the emergency path genuinely independent of the tested failure domain?
12. Are operators verified/selected securely without trusting client-supplied emergency flags?
13. Are anti-self-approval and SoD controls—or approved exceptions—enforced?
14. Are backup operators/approvers ready when someone is unreachable?
15. Can a **meaningful, safe recovery action** actually execute at the target?
16. Are unauthorized users tested and confirmed blocked?
17. Are cross-tenant/out-of-scope resources/actions tested and blocked where policy requires?
18. Are privileges prevented from auto-extending past TTL or closed incidents?
19. Are activations, target actions, and privilege closures audited?
20. Do SOC/independent observers receive alerts on expected schedules/channels?
21. Are alternate evidence mechanisms available when primary PAM/broker/audits fail?
22. Are session recordings scoped properly and protected from leaking secrets?
23. Is credential custody protected without writing secrets into tickets/logs/source code?
24. Are rotation/resealing and target rejection of old credentials tested per policy?
25. Are tokens, refresh tokens, local logins, and active sessions addressed?
26. Post-closure, are **target readbacks/effective-access negative checks** executed?
27. Are `UNKNOWN` statuses used honestly when targets/tokens/sessions cannot be read?
28. Do Joiner emergency operators pass proofing/training/approvals?
29. Do Movers lose obsolete emergency eligibility/roles/roster entries?
30. Do Leavers lose personal rights, custody, and known credentials?
31. Are stale Mover/Leaver events blocked from re-granting emergency roles?
32. Are contractor expiries and rehires prevented from auto-restoring historical rights?
33. Do recovery workloads/services carry separate owners and identity/credential lifecycles?
34. Are automation principal roles, audiences, and environments tested?
35. Are break-glass account owners updated when human creators leave?
36. Are TTL boundaries, clock skew, and stale caches tested?
37. Are **activation success, recovery success, and closure verification success** separated?
38. Are PASS/FAIL/INCONCLUSIVE/BLOCKED scores strictly evidence-driven?
39. Are KPIs tracking dependency coverage, recovery times, alert latency, and residual privileges?
40. Do remediation findings carry owners, deadlines, and independent verification?
41. Are rescue paths retested after IdP, PAM, MFA, cloud policy, and credential changes?
42. Can you prove **usability in emergencies without becoming a standing backdoor**?

## 33. Conclusion

**Emergency testing** proves that an **Emergency Access / Break-glass** capability is both **available when normal systems fail** and **unable to weaken security controls post-recovery**. Complete testing moves beyond login checks to verify **failure dependencies, authority, custody, recovery actions, negative authorization, audits/alerts, TTLs, revocation, credential rotation, and target readbacks**. Results must accurately state the exercise tier, untestable conditions, and unresolved residual privileges.

Within the **Identity Lifecycle**, every emergency operator, backup account, privileged role, and workload identity has a lifecycle: **Joiners** are vetted before receiving rescue eligibility, **Movers** shift privileges and responsibilities, and **Leavers** must lose both entitlements and ability to reuse old credentials. **IdP/SSO** handles standard authentication, **SCIM/connectors** manage supported provisioning, **RBAC/ABAC and PAM/PIM** constrain or elevate special rights, while **auditing/reconciliation** verify true post-incident access state. An organization can call its rescue mechanism trustworthy only when **recovery paths genuinely succeed under defined failure scenarios and privileges close with target-side evidence**, preventing **residual access** from becoming the price paid for resilience.
