# Recovery Testing in IAM: Testing Restoration and Proving Access Control Remains Accurate

## 1. What Is Recovery Testing?

In **Identity and Access Management (IAM)**, **recovery testing** is a planned verification activity proving that the system can recover after an incident **and** continue accurately enforcing identity, authentication, authorization, and revocation rules. Tests may simulate directory node failures, IdP loss, database corruption, replication lag, entire region loss, wrong signing keys, or restoring from an older backup.

Recovery testing is an essential part of **IAM resilience**. Having two servers, daily backups, failover configuration, or a break-glass account **is not proof** of recoverability. Proof appears only when running real flows, measuring timings, reconciling state, and recording pass/fail outcomes against pre-defined criteria.

Within the **Joiner–Mover–Leaver (JML)** model, recovery tests must answer harder questions than "can someone log in yet?":

- **Joiner:** does a new hire created before/during the incident end up with exactly one account and permitted initial rights?
- **Mover:** do groups and roles revoked during role transfer reappear after failover or restore?
- **Leaver:** are departed accounts blocked across IdP, directory, apps, sessions, SCIM targets, and enforcement points within committed deadlines?
- **Service account:** can workloads fetch valid tokens post-recovery without falling back to broad shared secrets?
- **Auditing:** can you prove who triggered recovery, what changes occurred, and when the system became safe enough to reopen traffic?

### Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish recovery testing, backup verification, HA testing, DR game days, chaos experiments, and security validation.
2. Build a test plan with scope, prerequisites, **RTO/RPO**, safety criteria, and stop conditions.
3. Design both **positive** and **negative** test suites covering IdP/SSO, LDAP/AD, OIDC/SAML, SCIM, RBAC/ABAC, service accounts, and break-glass.
4. Measure actual recoverability, JML lag, residual access, and post-restore/failback convergence.
5. Feed test findings into runbooks, deployment gates, and remediation plans.

## 2. How Does Recovery Testing Differ from Related Testing?

| Activity | Verification Scope | Example | Limitation if Performed Alone |
|---|---|---|---|
| **Backup integrity check** | Copy is readable; checksum/manifest valid | Verifying IdP backup checksums | Does not prove data restores successfully |
| **Component restore test** | Restore one component in a test environment | Restoring directory into lab | Does not verify final SSO and provisioning flows |
| **HA / failover test** | Fail over to healthy replica/node | Shutting down one IdP node | Does not test regional loss or shared data corruption |
| **DR recovery test** | Recover end-to-end dependency chain | Losing region hosting IdP, directory, and KMS | Expensive setup; requires explicit security criteria |
| **Failback test** | Return to primary after DR served traffic | Resyncing region A after 1 hour on region B | Returning easily triggers split-brain or overwrites newer state |
| **Security recovery test** | Recover from suspected compromise | Selecting clean snapshot, rotating exposed keys | Cannot rely solely on service health/status |
| **Chaos / fault-injection experiment** | Test unverified failure hypotheses | Cutting LDAP connectivity or adding controlled latency | Does not necessarily cover full DR procedures |
| **Game day / tabletop exercise** | Test human procedures and coordination | Drilling who approves break-glass | Verbal walkthroughs do not prove technical recovery |

**Complete recovery testing must cover both availability and permission correctness.** An `HTTP 200` from the IdP health endpoint does not tell you whether a disabled user can still log in.

### 2.1 Relationship to Daily Operations

- Monitoring detects symptoms and triggers incidents.
- Backups/replication supply recovery mechanisms.
- Runbooks specify steps and operational authority.
- Break-glass provides emergency admin access when SSO/PAM fails.
- Recovery testing proves **these pieces work together** under realistic conditions.
- Post-test reviews feed gaps into backlogs and schedule re-testing after fixes.

## 3. Three Goal Groups That Must Pass Simultaneously

### 3.1 Service Availability

Verify new logins, token refreshes, API access, directory read/write, account provisioning, group updates, permission revocations, machine services, and admin paths. Each flow may recover at a different timestamp.

### 3.2 Security Correctness

Verify cases that must be rejected:

- Tokens with bad signatures, wrong `iss`, wrong `aud`, expired, or before `nbf`.
- `DISABLED` or `TERMINATED` users cannot establish **new sessions**.
- Revoked roles cannot execute corresponding actions.
- Cross-tenant subjects/roles cannot access another tenant.
- Sessions or credentials **revoked per system contract** cannot be used past committed deadlines.
- Break-glass admins outside scope or time limits cannot access systems.

**Important note:** an already-issued JWT access token may remain accepted until `exp` if APIs validate signatures offline without immediate revocation. When testing, use the system's **actual revocation deadline** rather than assuming directory disablement instantaneously voids every token.

### 3.3 Data Integrity and Convergence (Data Correctness)

HR stores, IAM, directories, IdPs, policy engines, caches, and SaaS apps may sync asynchronously. Recovery tests must check **desired state** against **actual state**:

1. Which state did the authoritative source decide?
2. Which version does the restored/failed-over copy contain?
3. Which events occurred after the recovery point?
4. Which targets ACKed operations? Does ACK prove target state is accurate or merely that a message arrived?
5. After replay, did duplicate accounts or old roles reappear?

Recovery cannot be deemed successful if users can log in while Leaver/role states remain wrong.

## 4. Scoping Tests from the Dependency Map

A recovery test plan must start from **actual transaction paths**, not a server list.

```mermaid
flowchart TB
    HR["HR / Joiner–Mover–Leaver"] --> IAM["IAM workflow + durable events"]
    IAM --> DIR["Directory / LDAP / AD"]
    IAM --> IDP["IdP / SSO / Authorization Server"]
    IAM --> SCIM["SCIM queue + provisioning connectors"]
    DIR --> IDP
    IDP --> APP["Application / session"]
    IDP --> KEY["JWKS / signing key publication"]
    KEY --> API["API / Resource Server"]
    APP --> API
    DIR --> PDP["PDP: RBAC / ABAC"]
    PDP --> API
    SCIM --> SAAS["SaaS / target apps"]
    IAM --> AUDIT["Audit / incident ledger"]
    IDP --> AUDIT
    API --> AUDIT
    REC["Recovery test controller"] -. "inject + observe" .-> DIR
    REC -. "inject + observe" .-> IDP
    REC -. "verify" .-> API
    REC -. "verify" .-> SAAS
```

This is a reference diagram: an IdP might use an internal identity store, APIs might query the PDP directly, SaaS apps maintain separate sessions, and some systems do not use LDAP. Confirm every dependency from configurations and telemetry in the environment under test.

### Component Coverage Matrix

| Component | Simulated Fault | Positive Test | Negative/Security Test |
|---|---|---|---|
| IdP / OIDC | Token endpoint or region outage | Valid user logs in again after cutover | Disabled user, fake issuer, bad-signature token rejected |
| SAML federation | Broken metadata/certificate | SP accepts valid assertion post-recovery | Assertion with bad signature/audience/replay rejected |
| Directory / AD | LDAP node, KDC, or write path down | Search/bind/modify work on sufficiently fresh source | Old groups/disabled state do not reopen access |
| MFA | One provider/method outage | Pre-enrolled backup factor works per policy | No MFA bypass or unverified recovery |
| JWT/JWKS | JWKS endpoint down, key rotation | Tokens signed by trusted cached keys remain valid | Unknown `kid` never auto-accepted |
| RBAC/ABAC | Stale PDP/cache | Valid roles/attributes enforced | Revoked roles or wrong context rejected |
| SCIM | Target failure or retry backlog | Provisioning converges to target state | No duplicate users, no fake Leaver "completion" |
| Sessions / tokens | Store failure, old snapshot restore | New sessions have accurate TTL and policy | Revoked sessions never resurrect outside contract |
| Service accounts | Issuer/KMS down | Workloads obtain valid credentials/tokens | Revoked credentials or wrong scopes fail |
| Management plane | SSO/PAM down | Break-glass operates within scope | Old accounts or Leavers cannot open emergency access |
| Auditing | SIEM/network outage | Logs stored durably and replayed | No hidden log gaps |

## 5. Defining RTO, RPO, and Risk Windows

### 5.1 Verifiably Measuring RTO

**RTO (Recovery Time Objective)** is the target time to restore a defined function. Record independent milestones:

- `T_failure`: time the fault begins in the test.
- `T_detected`: time the system or ops team detects it.
- `T_declared`: time the incident is declared.
- `T_cutover`: time traffic shifts to the recovery environment.
- `T_functional`: time essential transactions succeed end-to-end.
- `T_secure`: time required security-correctness checks pass.
- `T_closed`: time reconciliation, audits, and emergency mode closure finish.

For example, if the fault starts at 10:00 and DR logins succeed at 10:18, actual login recovery is **18 minutes**. If it takes until 10:27 to prove Leavers cannot log in via DR, do not report "IAM fully recovered in 18 minutes." Report `functional recovery=18m` and `security-validated recovery=27m` separately.

### 5.2 Measuring RPO

**RPO (Recovery Point Objective)** describes acceptable data-change loss over time. When restoring snapshot T0 during an incident at T1:

\[
\text{Recovery point age}=T_1-T_0
\]

However, **snapshot age does not equal actual data loss**: if transaction logs or a durable JML journal survive, post-T0 events can still replay. Conversely, if events existed only on the primary without syncing, HR or alternate sources may require reconciliation.

Accurate measurement must identify:

- Verified commit/recovery-point timestamp of each store.
- Transactions/events committed pre-incident yet missing in the restored copy.
- Which events can reliably replay and were confirmed at targets.
- Which data is unrecoverable, the owner, and impact.

### 5.3 Permission Revocation Deadlines

For Leavers, a dedicated metric to measure is:

\[
\text{Residual access window}
=T_{\text{last unauthorized-eligible access}}-T_{\text{effective revocation}}
\]

In practice, you cannot claim exact observation of the "very last" access on every service. Use **negative probes**, logs, and per-enforcement-point deadlines to bound the latest point access was blocked, along with any remaining uncertainty interval.

Never equate `T_event_published`, `T_queue_ack`, or `T_directory_disabled` with `T_enforced`. An application may keep accepting its own session after directory disablement.

## 6. Setting Acceptance Criteria Before Execution

Recovery tests must have **explicit PASS/FAIL conditions**. Defining criteria after viewing results tempts teams to call unsafe tests successful.

### Sample Acceptance Table

| Category | Illustrative Criterion | When It FAILS |
|---|---|---|
| SSO availability | Valid synthetic login finishes before approved RTO | Incomplete or exceeds RTO |
| Token correctness | Every JWT checked for signature/`iss`/`aud`/`exp` | Invalid token accepted |
| Directory | Search and write verified on DR path | Read works while disable silently fails undetected |
| Leaver | No access past per-target deadline | Any path lets Leaver in past deadline |
| Mover | Revoked roles unusable for sensitive actions | Old role reappears post-restore/failover |
| Joiner | No duplicate accounts, stable mapping | SCIM replay creates duplicate or orphan accounts |
| SCIM | Backlog drained, target state read back | Marked completed solely from queue ACK |
| Break-glass | Independent auth, time box, and audit | Shared credentials, untraceable, unrevoked |
| Auditing | Test events traceable by correlation ID | Missing evidence goes unreported |
| Failback | JML state converges, no split-brain | Older primary overwrites newer DR state |

Exact minute thresholds should follow business, architecture, and security standard analysis. For core security negative tests, enforce **zero tolerance** for forged tokens or disabled users retaining access past deadlines.

## 7. Safety When Running Recovery Tests

### 7.1 Choosing Environments by Impact Tier

Three typical tiers:

1. **Sandbox/lab:** restore scrubbed copies; verify tooling, schemas, key recovery, and runbooks.
2. **Production-like pre-production:** simulate topology, federation, replication, and integrations with test identities/targets.
3. **Controlled production exercise:** only when authorized, with approved blast radius, rollback paths, monitoring, communications, and emergency kill switches.

Passing in lab does not prove production configs match identically. Conversely, never cause a production outage merely for realism before data and users are protected.

### 7.2 Limiting Scope and Stop Conditions

Document prior to execution:

- Approver, test owner, incident commander, Security reviewer, and operator.
- Permitted systems/tenants, regions, identity cohorts, APIs, and SaaS targets.
- Execution window, notification process, maximum duration, and termination criteria.
- Baseline load/latency, backups, health checks, and evidence repository.
- Abort paths if faults spread: stop injection, roll back routing, restore config, and independent communications.
- **Immediate stop** triggers if unauthorized permissions, data leakage, unapproved system failover, or loss of mandatory auditing occur.

### 7.3 Using Controlled Test Identities and Data

Never run Leaver tests against real employee accounts or ad-hoc production admin accounts. Create fixtures:

| Fixture | Pre-Fault State | Action During Test | Post-Recovery Expectation |
|---|---|---|---|
| `test-joiner` | No account yet | Emit Joiner event | Exactly one account created, least privilege |
| `test-mover` | Holds `expense-approver` | Transfer to Support, remove role | Cannot approve past deadline |
| `test-leaver` | Holds account and session | Emit Leaver disable | New login blocked; sessions/targets handled per contract |
| `test-active` | ACTIVE, standard roles | Unchanged | Login and permitted actions still succeed |
| `test-privileged` | Holds test admin role | Revoke admin or change context | Privileged actions denied |
| `test-m2m` | Holds valid credential/token | Rotate/revoke one credential | Only still-trusted tokens/credentials work |

Fixtures require **tenant ID, stable subject ID, event version, expected state**, and a cleanup plan. Test accounts must carry labels, owners, expiration dates, and deletion policies so they do not become lingering accounts.

## 8. Steps of an End-to-End Recovery Test

```mermaid
flowchart TD
    A["Scope + PASS/FAIL criteria"] --> B["Baseline + backup + test identities"]
    B --> C["Controlled failure injection"]
    C --> D["Detect + declare + measure T_detected"]
    D --> E["Runbook / break-glass / failover / restore"]
    E --> F["Positive tests: login, token, API, JML"]
    F --> G["Negative tests: disable, revoked role, bad token"]
    G --> H{"Security correctness achieved?"}
    H -- "No" --> I["Keep restricted / rollback / incident"]
    H -- "Yes" --> J["Reconcile SCIM + sessions + audits"]
    J --> K["Failback, cleanup, and measure RTO/RPO"]
    K --> L["Evidence + review + remediation + retest"]
```

### Phase A — Preparing the Baseline

1. Record topology and dependency versions: IdP, directory, MFA, DNS, KMS, SAML trust, SCIM connectors, and PDP.
2. Snapshot baseline users/groups/state from authoritative sources and test targets.
3. Ensure recovery points are reachable; verify manifests/checksums and authorized decryption paths.
4. Capture current fixture states, token expiries, sessions, and permissions.
5. Ready dashboards for synthetic logins, token issuance, directory read/write, JML backlogs, and auditing.
6. Verify break-glass access before cutting primary dependencies.

### Phase B — Injecting Faults

Use only approved methods—such as isolating a test LDAP replica, blocking network paths to an IdP node, disrupting a mock SCIM target, timing out a test JWKS endpoint, or simulating an older recovery point.

Record **fault start time**, execution conditions, blast radius, and operator. Never mix multiple unplanned faults in a first drill, as it obscures root causes and impact measurements.

### Phase C — Detection and Decision Making

Check whether telemetry distinguishes:

- Genuine login outages from wrong-password attempts.
- Directory search failures from directory write failures.
- IdP unavailability from MFA provider unavailability.
- JWT signature failures from token endpoint downtime.
- Failed SCIM targets from merely slow queues.

Responders must choose failover, restore, or degraded mode using runbooks and security state, not just a ping/health endpoint.

### Phase D — Recovery

Execute according to architectural support:

1. Unlock emergency administrative access if normal paths are down.
2. Restore prerequisite dependencies: network/DNS/TLS, key services, storage, directory, IdP, and policies per real system order.
3. Verify issuer/signing key trust, SAML metadata, and MFA flows.
4. Reconcile **desired JML state** from journals/HR against restored state.
5. Drain backlogs with rate-limited idempotent retries; avoid thundering herds.
6. Validate each gate before opening traffic broadly.

### Phase E — Verification and Failback

Run authentication/authorization transaction suites and read back per-target state; once primary recovers, test failback with fencing and sync events generated while DR served traffic. Revoke break-glass privileges, temporary secrets, and test sessions; retain records of results and deviations.

## 9. Testing SSO/OIDC During Incidents and Post-Recovery

### 9.1 Positive Flows

- An ACTIVE user with valid MFA signs in using **Authorization Code + PKCE** where configured for the application.
- IdP returns tokens with accurate `iss`, `aud`, `exp`, `scope`, and signature; resource servers verify via trusted JWKS.
- New tokens issued by a backup region/issuer are accepted **only when** the app trusts it and binds subjects accurately.
- Refresh tokens work per policy if recovery requires session continuity; disallowed sessions force re-login.
- Logout and session invalidation operate within committed product boundaries.

### 9.2 Negative Flows

- Tokens signed by untrusted keys, unknown `kid`, wrong `iss`/`aud`, bad signatures, expired, or tampered payloads must be rejected.
- OIDC callbacks with mismatched `state`, `nonce` where applicable, unregistered redirect URIs, or invalid PKCE verifiers must be rejected.
- Leaver accounts cannot start new sessions on either primary or DR issuers.
- Subject linking across two issuers must never rely solely on client-supplied email; require verified identity binding.

### 9.3 JWKS Endpoint Outages and Key Rotation

A resource server caching JWKS can validate JWTs signed with still-trusted cached keys. When a new token carries an uncached `kid`, the verifier must follow policy and **reject unverified tokens**, never turning off signature checks for availability.

Test two scenarios separately:

1. **JWKS endpoint unavailable while old key stays valid:** valid requests succeed within TTL/trust bounds.
2. **Key rotation before verifier refreshes:** new tokens need the new key; observe proper rejection/handling and recovery of key publication.

Do not count every API returning 401 for missing keys as an availability pass. Nor count accepting unverified tokens as a recovery pass.

## 10. Testing SAML and Session Continuity

### 10.1 SAML Federation

After restore/failover, Service Providers must verify:

- Assertions are signed by the trusted IdP/certificate matching metadata.
- Audience/recipient/destination, validity windows, and replay protections are enforced.
- `NameID`/subject linking maps to the right internal account and tenant.
- Disabled users or revoked roles do not gain access from stale assertion/group claims outside policy.

Test forged assertions with **bad signatures** and replays in authorized environments. An SP accidentally disabling signature checks after DR is a critical defect.

### 10.2 Sessions and Caching

Recovery tests must distinguish:

1. **New logins:** require IdP/SSO interaction?
2. **Existing sessions:** do apps keep serving within policy TTL?
3. **Token refreshes:** require the broken authorization server?
4. **Per-request authorization:** call PDP/introspection/directory or validate JWTs locally?
5. **Revocation:** on Leaver/Mover, how long until old sessions and permissions are blocked?

If the architecture intentionally chooses **not to restore sessions**, verify users are cleanly prompted to re-authenticate post-recovery. If restoring session snapshots, prove logged-out/revoked sessions do not resurrect.

## 11. Testing Directory, LDAP, and Kerberos

### 11.1 Separating Read, Bind, Write, and Replication

A directory answering searches can still fail account-disable writes. Use dedicated probes:

| Probe | Example Check | Meaning |
|---|---|---|
| DNS/discovery | Domain controller/LDAP SRV resolves properly | Clients locate endpoints |
| TLS connection | LDAPS/StartTLS and valid certificates | No TLS verification bypass on failover |
| Search/read | Query test identity by stable ID | Lookups work within scope |
| Bind/auth | Authenticate validly configured test identity | Auth path works |
| Write/modify | Update test attribute or disable fixture | JML can modify account state |
| Replication | Compare state across replicas | Detects stale data and convergence |
| Kerberos/KDC (if used) | Obtain fresh ticket in test environment | Avoids mistaking cached logon for healthy KDC |
| Group membership | Read roles post-Mover/Leaver | Prevents stale authorization |

### 11.2 Single-DC Loss Test

Simulate an unresponsive domain controller. Verify client discovery/load balancing shifts to healthy DCs while preserving certificates and service bind accounts. Post-failover, do not merely search for users; test **modifying permissions or disabling a test user** on an authorized write path.

### 11.3 Replication Lag Test

1. Write `U.DISABLED` to an authoritative writer and record vendor-specific commit/version proof.
2. Intentionally hold one replica unconverged.
3. Point IdP/policy reads in the test environment to that stale replica.
4. Send login and sensitive-action requests; verify freshness/fail-closed policy compliance.
5. Restore replication and verify all replicas converge.

Note: AD DS and LDAP directories differ in topology, semantics, and restore tooling. Do not assume one version check or single-writer pattern fits every product.

## 12. Testing Joiner – Mover – Leaver

### 12.1 Joiner: No Duplicates After Timeouts and Replay

A Joiner fixture holds a stable `internalSubjectId`. While primary is unavailable:

1. Emit Joiner event, recording `eventId`, desired state, and effective time.
2. Observe `PENDING` state while provisioning cannot run.
3. Recover or fail over, then replay the event **idempotently**.
4. Query and inspect accounts via external ID/subject mapping in directory, IdP, and SCIM targets.
5. Prove each system holds exactly one intended object with minimal roles and zero duplicates.

If `POST Create` times out after the target actually created the user, the connector should **read back before retrying** where API supports it, rather than blindly re-creating.

### 12.2 Mover: Old Roles Must Not Resurface

Suppose a test user transfers from Finance to Support:

- Pre-fault: holds `finance-approver`.
- During fault: HR/IAM records `remove finance-approver`, `add support-agent`.
- Post-restore: directory/IdP/PDP/SCIM targets must converge to the new state.
- Negative test: user cannot approve Finance transactions past the revocation deadline.
- Positive test: user can execute valid Support actions once provisioning finishes.

Note grant/revoke ordering per policy. For privileged roles, organizations may prioritize **remove before add** to shrink excess-privilege windows.

### 12.3 Leaver: Verify at Every Enforcement Point

A Leaver test must inspect multiple layers:

| Layer | What to Observe | Insufficient Evidence |
|---|---|---|
| HR/IAM | Desired state = DISABLED/TERMINATED, event persisted | Event visible only in UI |
| Directory | Disable/group removal confirmed | One replica shows disabled without checking replication |
| IdP | New logins and issuance/refresh blocked per policy | Health endpoint returns 200 |
| App session | Sessions terminated per contract or bounded expiry | Account disabled in IdP alone |
| API token | Tokens past revoke/deadline unusable outside policy | Checking JWT `exp` without permission checks |
| SaaS / SCIM | Target readback confirms `active=false`/role removal | Queue reports PATCH sent |
| Break-glass | Leaver operator stripped of emergency credential access | Primary SSO disabled |
| Auditing | Evidence linked by correlation/event ID | Ticket comment saying "done" |

Never mark `COMPLETED` while a critical target remains `PENDING`, especially past revocation deadlines. Report `PARTIAL RECOVERY` with explicit risk and owners.

### 12.4 Out-of-Order Events

Test event sequence:

```text
v71: U.ACTIVE
v72: U.ROLE_REMOVED(finance-approver)
v73: U.DISABLED
```

After processing `v73`, simulate a consumer redelivering `v71` on retry. If the system uses "last message wins," the user risks resurrection. Recovery tests must verify **versioning/fencing/tombstones or reliable reconcilers** prevent stale events from overwriting newer state.

## 13. Testing SCIM, Connector Backlogs, and Authorization Policies

### 13.1 SCIM

When a SaaS target is unavailable during the test:

1. IAM durably persists desired state and event ID.
2. Connector retries with backoff/jitter without infinite loops causing overload.
3. Dead-letter/failed states trigger alerts with assigned owners.
4. Once the target recovers, workers process idempotently and check **actual target accounts/groups**.
5. `active=false` updates or group removals are never skipped just because an earlier user-create step failed.
6. Audits record confirmations, retry histories, and propagation latency.

SCIM may not directly control every in-app SaaS session; tests must evaluate target-specific logout/revocation capabilities.

### 13.2 RBAC/ABAC and Stale Policies

After failover, a policy engine might restore an older policy while newer attributes/roles have not replicated. Tests must cover:

- Positive: valid groups receive proper actions on authorized resources.
- Negative: revoked roles, wrong tenants, wrong resources/actions, or bad device posture are denied.
- Versioning: verify exact policy versions and attribute freshness.
- Caching: invalidations reached PEPs with no stale `allow` beyond limits.
- High risk: lacking sufficiently fresh sources, sensitive actions **fail closed** per runbook.

If `allow` decisions are cached, cache keys must include tenant, subject, resource, action, policy version, and required context. A cached decision for `read:profile` must never apply to `manage:users`.

## 14. Testing Service Accounts, Keys, and Break-Glass

### 14.1 Workload Identities and Client Credentials

Test at minimum:

- Services holding valid access tokens continue within policy TTL when the issuer fails.
- The DR token endpoint issues **new tokens** with accurate issuer/audience/scopes.
- Rotated signing keys or client certificates propagate to resource servers.
- Revoked or under-scoped credentials are denied.
- Zero temporary secrets or shared admin keys remain post-test.

A frequent blind spot appears **only after old tokens expire**. Stopping a drill after 2 minutes when access tokens live 15 minutes can miss a broken token-issuance path.

### 14.2 KMS/HSM and Signing Keys

For IdPs backed by KMS/HSM, test that recovery uses keys via vendor-supported paths; if non-exportable, follow an approved re-key/rotation procedure. Never copy private keys into unprotected files.

Mandatory negative cases: tokens signed by unauthorized keys, unknown `kid`, or untrusted issuers must never verify after failover.

### 14.3 End-to-End Break-Glass

A break-glass test has value when:

1. Primary SSO/PAM is simulated unavailable.
2. Designated personnel verify identity and open the emergency console via an independent path.
3. Activation links incident/test ID, owner, approver, scope, and time box.
4. Operator runs a **harmless, authorized** recovery action.
5. Session logs/audits or independent evidence collection capture activity.
6. Post-drill, all sessions, temp credentials, and emergency rights are revoked/reviewed.
7. Negative tests confirm undesignated staff or Leaver operators cannot enter.

An emergency account still needing the broken IdP **fails the test**, even if passwords and recovery codes sit safely in a vault.

## 15. Testing Backup/Restore and Multi-System Consistency

### 15.1 Test Tiers

| Tier | Content | Evidence |
|---|---|---|
| Backup check | Backup set accessible, checksums and manifest valid | Digests, timestamps, retention, access tests |
| Component restore | Restore database, IdP, or directory into isolated environment | Restore logs, schemas/versions, service health |
| Cryptographic restore | Recover/re-key per KMS/HSM, certificates/trusts | Key validation, JWKS/SAML tests |
| JML replay | Reapply post-snapshot decisions | Event IDs, versions, target readbacks |
| Integration | Logins, tokens, policies, SCIM, service accounts, audits | Synthetic transactions |
| Security | Revoked rights, sessions, or keys never restored | Negative test outcomes |
| Failback | Return to primary without overwriting newer DR state | Version/consistency proof, rollback tests |

### 15.2 Pre-Leaver Snapshot Restore Test

```mermaid
sequenceDiagram
    participant HR as HR / JML journal
    participant BK as Backup T0
    participant IAM as IAM recovery
    participant IDP as Restored IdP / Directory
    participant APP as API / SaaS target
    BK->>IDP: Restore snapshot T0: U ACTIVE
    HR->>IAM: Event v42: U DISABLED (T1 > T0)
    IAM->>IAM: Validate desired version v42
    IAM->>IDP: Reconcile disable v42
    IDP-->>IAM: Readback U DISABLED
    IAM->>APP: Revoke / reconcile target
    APP-->>IAM: Readback / enforcement confirmation
    IAM->>APP: Negative login/access probe
    APP-->>IAM: Denied per policy
    Note over IAM,APP: Pass security gate only with evidence
```

**Critical:** never open sensitive traffic from restored snapshot T0 before reapplying newer revocations. If HR/IAM journals are unreachable, use a restricted-functionality strategy or alternate verification; never assume every account in the snapshot remains valid.

### 15.3 Safe Restore Testing Under Suspected Compromise

The newest recovery point may already contain rogue admin accounts, overly broad roles, or exposed signing keys. Tests must prove the team can:

- Identify when data lost trust from audit/incident evidence.
- Select a clean recovery point, isolate the recovery environment, and check integrity.
- Audit identity sources, groups, policies, MFA enrollments, and admin accounts.
- Revoke/rotate suspect credentials or keys.
- Reconcile valid JML events occurring after the clean recovery point.

Successful restore and API 200 responses are **insufficient** if a backdoor or unauthorized admin privilege survives.

## 16. Controlled Fault-Injection Scenario Suite

Run these scenarios in authorized environments with owners, stop conditions, and rollbacks. "Inject" refers to simulating faults within a **test scope**, never recklessly disrupting production infrastructure.

| Scenario | Hypothesis to Verify | Typical FAIL Condition |
|---|---|---|
| Stop one test IdP node | Load balancer shifts to healthy nodes | Prolonged login errors, clients pinned to dead node |
| Isolate test IdP region | DR cutover fast enough, accurate issuer/trust | DNS switched yet OIDC/SAML verification fails |
| Block LDAP reads | IdP/app classifies unavailable properly | Timeouts saved as NOT_FOUND in long negative cache |
| Block directory writes | Leaver events are not lost | Search health stays green while disable silently fails |
| Induce replication lag | Policies block stale roles past bounds | Leavers/privileged users allowed |
| Make JWKS endpoint unavailable | Valid cached public keys work within TTL | Signature verification disabled to preserve traffic |
| Rotate test signing keys | Verifiers refresh keys/trust properly | Unknown `kid` accepted or recovery stalls |
| Block SCIM target | Durable backlog, idempotent, target readback | Queue ACK marked completed |
| Restart PDP cache | Limit stampede and stale `allow` | Directory overloaded; revoked roles resurrect |
| Restore session snapshot | Revoked sessions stay dead | Leaver reuses session past deadline |
| Lose KMS/secret store | Recovery-key path works as designed | Backups exist but cannot be decrypted |
| Lose PAM/SSO admin | Break-glass independent and audited | Must log into broken system to repair it |
| Fail back to old primary | Fencing and reconciliation prevent split-brain | Stale ACTIVE overwrites newer DISABLED |
| Audit sink down | Durable storage/replay or declared gap | Emergency actions go unrecorded |

Every scenario requires **baseline values, reproduction steps, expected results, evidence, and cleanup**. Combine multiple faults gradually only after single-fault tests stabilize.

## 17. Sample Test Plan in YAML

The following is a **design documentation example**, not configuration for a specific test runner; it contains no passwords or tokens:

```yaml
recoveryTest:
  id: "IAM-RECOVERY-DR-009"
  title: "Region failover with JML reconciliation"
  environment: "pre-production"
  scope:
    systems: ["idp", "directory", "iam-events", "policy", "scim-test-target"]
    tenants: ["tenant-test"]
    subjects: ["test-active", "test-mover", "test-leaver", "test-joiner"]
  owners:
    testLead: "iam-reliability-team"
    securityReviewer: "security-team"
    incidentCommander: "oncall-lead"
  prerequisites:
    backupVerified: true
    rollbackDocumented: true
    emergencyAccessTested: true
    expectedStateCaptured: true
  injection:
    type: "isolate-primary-idp-region"
    maxDurationMinutes: 30
    stopConditions:
      - "cross-tenant access observed"
      - "unauthorized privileged action observed"
      - "impact outside approved scope"
  objectives:
    loginRtoMinutes: 20
    preventLeaverAccessAfterDeadline: true
    noRevokedPrivilegedRole: true
    noDuplicateJoiner: true
    auditMustBeTraceable: true
  evidence:
    correlationId: "recovery-dr-009"
    artifacts: ["timeline", "synthetic-results", "jml-readback", "audit"]
  closure:
    failbackVerified: false
    temporaryAccessRevoked: false
    signedReview: false
```

In practice, fields like `backupVerified` should link to actual evidence rather than relying on a self-typed boolean. `loginRtoMinutes: 20` is illustrative only; each team needs an individually approved RTO.

## 18. Automating Tests via APIs and Java

In a Java platform, separate **recovery orchestration** from **correctness assertions**. Test automation uses test accounts/tenants to execute valid and invalid requests on a schedule or after failover completes.

### 18.1 Minimum Assertion Set

Do not check `status == 200` alone. Assert:

- Internal subject and tenant match post-login.
- Token issuer, audience, signature, expiration, and scopes verify.
- Valid `read` API calls succeed.
- Recently revoked API actions return deny decisions.
- Leavers cannot establish new sessions.
- SCIM targets reflect the exact final state.
- Correlation IDs appear in audits.

### 18.2 Contract-Level JUnit 5 Example

The snippet below illustrates test **structure**. `RecoveryProbe` is a custom interface; real implementations need authorized test clients and must never log credentials. Do not run fault injection inside unit tests:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

interface RecoveryProbe {
    boolean activeUserCanLogin();
    boolean disabledUserCanStartNewSession();
    boolean revokedApproverCanApprove();
    boolean invalidSignatureTokenIsAccepted();
    boolean joinerHasSingleTargetAccount();
    boolean revocationIsConfirmedAtTargets();
}

final class IamRecoveryContractTest {
    private final RecoveryProbe probe = TestRecoveryEnvironment.probe();

    @Test
    void activeIdentityCanAuthenticate() {
        assertTrue(probe.activeUserCanLogin());
    }

    @Test
    void disabledIdentityCannotOpenNewSession() {
        assertFalse(probe.disabledUserCanStartNewSession());
    }

    @Test
    void revokedPrivilegeStaysRevoked() {
        assertFalse(probe.revokedApproverCanApprove());
    }

    @Test
    void untrustedTokenIsRejected() {
        assertFalse(probe.invalidSignatureTokenIsAccepted());
    }

    @Test
    void provisioningDoesNotDuplicateIdentity() {
        assertTrue(probe.joinerHasSingleTargetAccount());
    }

    @Test
    void revocationReachesEnforcementPoints() {
        assertTrue(probe.revocationIsConfirmedAtTargets());
    }
}
```

`TestRecoveryEnvironment` is a placeholder, not an existing library. In real deployments, separate test config from production, run probes against deadlines, and implement `revocationIsConfirmedAtTargets()` via **per-target readback**, not merely checking an empty queue.

### 18.3 Avoiding Flaky Tests

IAM systems exhibit eventual consistency. Instead of `sleep(10000)` hoping accounts synced, tests should **poll with bounded timeouts**, stop conditions, and correlation IDs. Outcomes must distinguish:

- `PASS`: desired state reached before deadline.
- `FAIL`: wrong state or deadline exceeded.
- `BLOCKED`: unable to run due to missing permissions or test-dependency outage.
- `INCONCLUSIVE`: insufficient evidence to confirm; never auto-promote to PASS.

Poll with backoff and concurrency limits to avoid hammering directories/SCIM immediately after recovery.

## 19. Collecting Evidence and Reporting Post-Test

### 19.1 Minimum Contents

1. Approved plan and scope: environment, window, runners, hypotheses.
2. Baselines and expected states for fixtures, policy/versions, and recovery points.
3. Timestamps for injection, detection, activation, cutover, security validation, failback, and closure.
4. Positive/negative assertion outcomes, including cases required to deny.
5. Directory/IdP/SCIM target readbacks and JML event IDs/versions.
6. Actual RTO/RPO, replication lag, backlogs, residual access, and unobserved intervals.
7. Audit/correlation IDs, any log gaps, and break-glass cleanup proof.
8. FAIL/BLOCKED/INCONCLUSIVE items, owners, and remediation deadlines.
9. Post-remediation re-run results and risk closure sign-off.

Never include passwords, refresh tokens, recovery codes, private keys, or unnecessary HR records in reports. Keep only references/IDs and policy-minimized data.

### 19.2 Sample Result Summary

| Item | Illustrative Result | Assessment |
|---|---|---|
| DR Login | Succeeded in 17 min, target 20 min | PASS |
| Directory write | Recovered in 23 min, target 20 min | FAIL |
| Leaver | One SaaS target stayed ACTIVE past deadline | Critical FAIL |
| Mover role removal | API denied revoked role | PASS |
| Token validation | Unknown `kid` rejected; valid issuer works | PASS |
| SCIM Joiner | Zero duplicate accounts | PASS |
| Auditing | Missing 4 min of logs; gap identified, replay pending | INCONCLUSIVE/PENDING |
| Break-glass cleanup | Sessions closed, credentials reviewed/rotated | PASS |

All table values illustrate reporting structure only. A test with an overdue Leaver failure **cannot be declared an overall PASS** simply because most other steps passed.

### 19.3 Turning Findings into Real Changes

When a criterion fails:

1. File an issue with clear reproduction steps and impact.
2. Assign owner to the right team: IAM, directory, IdP, SRE, Security, or SaaS integration.
3. Define interim mitigations if an immediate fix is not possible.
4. Fix architecture, runbooks, alerts, or policies.
5. Re-run **the exact failing negative case** and verify zero regressions.
6. Archive new evidence, update risk acceptances, and schedule the next drill.

## 20. Cadence and Recovery Testing Program

Not every test requires dropping an entire region. Mature programs layer multiple cadences:

| Test Cadence | Content | Benefit |
|---|---|---|
| Continuous / per deployment | Synthetic logins, token validation, revoked-role checks, SCIM canaries | Catch regressions early |
| Short periodic intervals | Component failover and write/read/replication probes | Verify per-component reliability |
| Scheduled game days | Full DR cutover in lab/pre-prod, JML reconciliation | Evaluate end-to-end coordination |
| Major changes | Signing key rotations, IdP upgrades, directory topology changes, MFA migrations | Validate new dependencies |
| Post-major incident | Reproduce root cause and run regression drills | Prove corrective actions work |
| Risk-governance driven | Clean-backup DR, break-glass, failback, audit continuity | Test rare, high-impact scenarios |

Actual cadence follows criticality, change velocity, safe simulation feasibility, and compliance needs. A "quarterly" calendar entry lacking technical assertions does not replace automated/verified checks.

### Maturity Levels

- **Basic:** backups exist, checksums checked, single-component restore follows docs.
- **Intermediate:** runbooks, synthetic flows, JML/negative access tests, and RTO/RPO reporting exist.
- **Advanced:** multi-region failover/failback drills, split-brain defenses, key recovery, auditing, and residual access measurement.
- **Continuous:** recovery assertions integrated into major changes, automated SLO/consistency tracking, and security regression gates.

## 21. Anti-Patterns to Avoid

**"If login works, it's a PASS."** Successful login does not prove Leavers are locked out or old policies were purged. Negative tests are mandatory.

**"Backup job reports SUCCESS, so no restore test needed."** Checksums and job statuses do not prove databases, signing keys, federation, and JML replay work together.

**"Shutting down one node tests DR."** Whole-region/tenant loss, DNS, and KMS carry distinct failure modes. Cover every dependency.

**"Test only while existing sessions remain alive."** Misses token endpoint outages when access tokens expire. Test both login and fresh issuance.

**"Switch regions and immediately open full traffic."** Leaver/role data in the secondary region may be stale. Security correctness gates traffic release.

**"Restore an old snapshot and trust its permissions."** Reconcile against JML journals/authoritative sources and targets.

**"SCIM PATCH succeeded means offboarding is done."** Request acceptance does not guarantee SaaS sessions/accounts/roles were blocked. Run readbacks and enforcement probes.

**"Replay events in arrival order."** Out-of-order/retries can resurrect stale ACTIVE state. Enforce designed versioning/idempotency.

**"When the IdP is down, accept invalid tokens to boost uptime."** That is an authentication vulnerability, not recovery.

**"Break-glass needs no audit while rescuing services."** Emergency paths require owners, scopes, time boxes, and evidence.

**"Use real employees for Leaver tests for realism."** Risks accidental lockouts and personal data exposure. Use approved fixtures.

**"One successful test lasts forever."** Changes to keys, IdPs, directories, policies, tenants, or apps can break recovery paths. Re-test on changes and schedules.

## 22. Recovery Test Execution Checklist

### Before Running

- [ ] Real IAM functions and failure domains identified?
- [ ] Approved owners, authorization, scope, stop conditions, and rollbacks documented?
- [ ] Test identities prepared for ACTIVE, Joiner, Mover, Leaver, privileged, and workloads?
- [ ] Expected states, source versions, event IDs, and permission baselines captured?
- [ ] Backup/recovery points, KMS/keys, and break-glass accessibility verified?
- [ ] Specific per-flow RTO/RPO and revocation deadlines defined?
- [ ] Synthetic positive + security negative tests and audit correlation IDs ready?

### During Execution

- [ ] Accurate timestamps recorded for inject/detect/declare/cutover/functional/security/failback?
- [ ] Directory read/write/replication tracked separately?
- [ ] Signatures, MFA, issuer/audience, and tenant isolation preserved under degradation?
- [ ] Leaver events, privileged role removals, and target confirmations preserved?
- [ ] Retries/stampedes bounded and fault injection aborted if unexpected risk arises?
- [ ] Every exception/timebox/break-glass action explicitly logged?

### After Running

- [ ] JML state converged across IdP/directory/PDP/SCIM targets?
- [ ] Leaver users, revoked roles, forged tokens, and cross-tenant requests denied?
- [ ] Zero duplicate Joiners, orphan accounts, or leftover temp admin rights?
- [ ] Failback fenced and prevented from overwriting with stale state?
- [ ] Temporary sessions/credentials closed or revoked?
- [ ] Actual RTO/RPO, residual access, audit gaps, and PASS/FAIL backed by evidence?
- [ ] Failures assigned owners, remediations, deadlines, and retest dates?

## 23. Case Studies

### Case A — DR Login Works, Yet Leaver Remains Active

Region A goes down at 09:00. Region B opens traffic at 09:12 and all ACTIVE synthetic logins succeed. However, B had not received a 08:58 Leaver event; the departed account continues starting sessions on B until 09:20.

**Task:** Evaluate the recovery test result, identify the security fail criteria, design controls preventing premature traffic opening, and explain how to measure residual access.

*Hint:* Functional recovery differs from security-validated recovery; JML journal, replication freshness, negative probes, and target readbacks.

### Case B — Clean Restore Yet Unable to Issue JWTs

The IdP database restores and the health endpoint returns 200, but KMS cannot provide signing keys and resource servers reject new tokens due to unverifiable signatures.

**Task:** Add the missing dependencies and tests required before declaring DR PASS.

*Hint:* Key recovery, JWKS rotation, end-to-end OIDC token issuance, JWT signature/`iss`/`aud`, and IAM operator access.

### Case C — SCIM Replay Creates Duplicate Accounts

During an outage, a Joiner succeeds at SaaS, yet the ACK back to IAM is lost. When the target recovers, the connector replays `POST Create` and creates a second user.

**Task:** Design idempotent retries, target ID recovery, and assertions so duplicate identities never slip through.

*Hint:* Stable internal IDs, `externalId`, lookup/readback, target consistency, and event IDs.

### Case D — Old Admin Role Resurfaces After Failback

During DR, a Mover loses admin rights on B. When A recovers, misordered replication pushes A's stale admin membership back to B. APIs start permitting privileged actions.

**Task:** Define failback guard conditions, negative tests, versioning/fencing mechanisms, and drill stop conditions.

*Hint:* Authoritative desired state, policy freshness, split-brain, revoked-role tests, and auditing.

### Case E — Break-Glass Drill Fails to Reach Console

On-call engineers hold emergency accounts, yet both the secret vault and MFA recovery depend on the IdP simulated down in the drill. The test must be aborted.

**Task:** Explain why the outcome is FAIL, and propose independent admin paths and secret custody that still audit who used privileges.

*Hint:* Failure domains, escrow, appropriate MFA, dual control, session logging, and cleanup.

### Case F — Debating Recovery Time

The incident starts at 10:00. IdP recovers at 10:15, APIs work at 10:18, Leaver revocation is verified at 10:28, and the final SCIM SaaS target converges at 10:42. Operations wants to report "IAM RTO = 15 minutes."

**Task:** Separate functional recovery, security validation, and target reconciliation milestones. Propose distinct SLO/RTO metrics for login, revocation, and provisioning.

*Hint:* No single number represents all of IAM; reports must clarify scope and incomplete items.

## 24. Key Takeaways

**Recovery testing** is not restarting a server or checking that a backup file exists. It is **proving through transactions, evidence, and timestamps** that IAM can recover from failure and keep authenticating, authorizing, and revoking permissions per policy. A strong recovery testing program measures **actual RTO/RPO**, includes security negative tests, verifies state across **IdP, directory, API/PDP, and SCIM targets**, protects **Joiner–Mover–Leaver** events, tests break-glass paths, and drills failback. Declare recovery successful only when **essential services work and zero residual access exceeds committed bounds**.
