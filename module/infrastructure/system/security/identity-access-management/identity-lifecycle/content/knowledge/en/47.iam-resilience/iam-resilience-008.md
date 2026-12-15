# IAM Disaster Recovery: Recovering from Disasters Without Compromising Access Control

## 1. What Is IAM Disaster Recovery?

**Disaster recovery (DR) for Identity and Access Management (IAM)** is the combination of architecture, procedures, data, personnel, and testing designed to restore identity and access management functions after a major incident. A disaster may destroy an infrastructure region, corrupt data, partition networks, render the Identity Provider (IdP) unavailable, lock out administrative access, or force a system shutdown to investigate an intrusion.

A successful DR strategy does more than bring the SSO screen back online. It must preserve **identity and permission correctness**:

- Valid users authenticate and access resources within permitted boundaries.
- Departed employees (**Leavers**) are not reactivated when older data is restored.
- Employees who changed roles (**Movers**) do not regain revoked groups/permissions.
- New employees (**Joiners**) receive accounts with accurate identifiers without duplicates at the IdP or target apps.
- Applications, service accounts, and admin planes never automatically drop authentication/authorization checks to meet uptime targets.
- Emergency decisions and recovery actions retain audit evidence.

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, IAM connects the **Joiner–Mover–Leaver** lifecycle with HR identity sources, directories, IdPs, SSO, SCIM, **RBAC/ABAC** policies, service accounts, and revocation mechanisms. DR must protect **this entire chain**, not just a single database.

### Opening Example

At 08:00, region A hosting the primary IdP and directory goes down. Region B holds standby servers, but still lacks several group updates and account disablements from 07:55 to 08:00. During those five minutes, HR confirmed two Leaver departures and one admin permission removal. Shifting all traffic to B immediately might restore logins, yet revoked permissions risk reappearing.

The DR decision here is not "do we have region B?", but **which requests region B is qualified to serve, what data needs reconciliation, and when sensitive operations may reopen**.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish DR from backup, high availability, failover, and business continuity.
2. Map IAM dependencies and prioritize functions for restoration.
3. Define RTO/RPO and *security invariants* for authentication, authorization, revocation, and provisioning.
4. Design DR topologies and recovery mechanisms for keys, data, and login sessions.
5. Build runbooks for regional failover, restoration, JML reconciliation, and failback.
6. Drill region loss, IdP/directory loss, signing-key loss, broken replication, and security incidents.

## 2. How Does DR Differ from Backup and High Availability?

| Capability | Question Addressed | Example | Limitation |
|---|---|---|---|
| **High availability (HA)** | Does the service continue if one component breaks? | Two IdP instances across two availability zones | Does not fix data deletions or bad configs replicating to all instances |
| **Failover** | How do we shift traffic/workloads to a healthy location? | Shifting from region A to B | May fail over to stale data or incompatible keys/policies |
| **Backup/restore** | Which recovery point do we restore state from? | Restoring directory snapshot and journal | May miss post-snapshot changes; usually not instantaneous recovery |
| **Disaster recovery** | How do we restore the **IAM capability chain** to accurate operations? | Restoring IdP, directory, signing keys, SSO, SCIM, auditing, and JML rights | Must coordinate people, data, networking, security, and target systems |
| **Business continuity** | What level of business operations continues during and after a disaster? | Selected read-only operations continuing with valid tokens | Not equivalent to full IAM restoration |

**Replication is not backup**: accidental account deletions, bad policy changes, or malware can propagate to replicas. **Backups do not guarantee RTO**: even with intact snapshots, restoring the IdP may require databases, secret stores, decryption keys, and network links that the disaster itself wiped out.

DR requires both **safe reduced-functionality operations** (*degraded mode*) and a plan to return to normal operations.

## 3. Identifying Critical IAM Flows Before Designing DR

Systems often have multiple dependency paths. Never lump everything under "IAM is down" without differentiating impact.

### 3.1 Function and Dependency Matrix

| Business Flow | Typical Dependencies | Failure Symptoms | What Must Be Restored |
|---|---|---|---|
| New OIDC login | IdP, directory/identity store, MFA, DNS, TLS, `/authorize`, `/token` | Redirects, MFA, or code exchange fail | End-to-end login with right issuer, clients, and policies |
| New SAML login | IdP, metadata, signing certificates, network | Cannot generate/verify assertions | Trust, audience, recipient, signature, and federation route |
| Token refresh | Authorization server, session/refresh state, key service | Access tokens expire and cannot renew | Token endpoint and accurate revocation |
| API using local JWT validation | JWT verifier, JWKS/public-key cache, RBAC/ABAC | May continue while IdP is down unless online policy required | Signatures, claims, permission freshness, and revocation |
| API using opaque tokens | Introspection endpoint, policy-bounded cache | Requests fail when introspection drops | Endpoint or degraded policy with approved TTL |
| Directory search/bind/write | AD/LDAP, DNS, Kerberos, replicas, storage | Logins, lookups, or account updates fail | Read/write paths and account-state consistency |
| Joiner | HR, IAM orchestrator, IdP/directory, SCIM | Cannot create accounts/groups | Durable events, idempotency, and target confirmation |
| Mover | Groups/roles/attributes, policies, SCIM | Old and new permissions may coexist | Latest desired state and old-role revocation |
| Leaver | Disablement, revocation, sessions, tokens, SaaS | Residual access | Block logins and confirm every enforcement point |
| Service accounts | Token issuer, client credentials, workload trust, KMS | Cannot obtain fresh tokens or service auth fails | Safely restored issuer/keys/credentials |
| IAM administration | SSO admin, PAM, consoles, MFA, break-glass | Operators locked out of systems needing repair | Independent, audited admin path |
| Auditing & incident response | Event journal, SIEM, log pipelines, clocks | Loss of visibility into permission edits | Complete evidence or explicitly tracked log gaps |

Not every product runs all components. For instance, an IdP may use an internal identity store without calling LDAP on every login; another app may keep its own session after SSO. Build an **actual dependency map** from traces, configs, and testing.

### 3.2 Control Plane and Data Plane

Logically, IAM architecture separates into:

- **Identity/control plane**: creating users, editing roles, policies, issuing tokens, directory writes, JML orchestration, connector config.
- **Enforcement/data plane**: APIs, gateways, applications, and services enforcing access decisions from tokens/sessions/policies.
- **Management/recovery plane**: consoles, backup repositories, KMS/HSM recovery, PAM or break-glass, audit controls.

During an IdP outage, an API validating verified JWTs and valid policies can continue serving until token expiry. This does not prove the control plane has recovered: new logins, refreshes, account disablement, or permission grants may still fail.

### 3.3 DR Dependency Diagram

```mermaid
flowchart TB
    HR["HR / JML event source"] --> IAM["IAM workflow + durable journal"]
    IAM --> DIR["Directory / LDAP / AD"]
    IAM --> IDP["IdP / SSO / Token Service"]
    IAM --> Q["SCIM queue + connectors"]
    Q --> SAAS["SaaS / target apps"]
    DIR --> IDP
    MFA["MFA / directory federation"] --> IDP
    KMS["KMS/HSM + signing/encryption keys"] --> IDP
    IDP --> APP["Application / session"]
    APP --> API["API / Gateway"]
    PDP["RBAC/ABAC PDP"] --> API
    DIR --> PDP
    IDP -. "JWKS / token" .-> API
    IAM --> AUD["Audit / SIEM"]
    IDP --> AUD
    API --> AUD
    REC["DR runbook + emergency access"] --> IAM
    REC --> DIR
    REC --> IDP
    BK["Backups + recovery manifest"] --> REC
```

The diagram shows DR can fail even if an IdP replica survives: directories, KMS, MFA, networking, policies, queues, and administrative paths can all act as **shared points of failure**.

## 4. Classifying Disasters by Scope and Trust Level

### 4.1 Infrastructure Incidents

- Loss of a node/cluster, availability zone, region, or cross-region connectivity.
- DNS, load balancer, reverse proxy, certificate/TLS, storage, KMS/HSM, or MFA provider failures.
- Loss of administrative access preventing operators from executing failover even when standby exists.

### 4.2 Data and Configuration Incidents

- Corrupted directory database, misconfigured IdP settings, failed schema migrations.
- Lost JML events or inverted group/role update ordering.
- Older backups incompatible with current policies or signing keys.
- Replication lag or split brain giving two regions conflicting disable states.

### 4.3 Security Incidents

- Suspected compromised signing keys, hijacked admin accounts, unauthorized policy edits, ransomware, or poisoned identity stores.
- Replicas or recovery points cannot be trusted solely because they are online.
- Procedures prioritize **containment, evidence preservation, clean point selection, and rotate/revoke** before widening traffic.

Never run a blind "fail over to any replica" procedure during suspected compromise. Standby copies may hold the same malicious data; restoring availability without verifying trust can sustain or widen an intrusion.

## 5. Defining RTO, RPO, and Minimum Service Levels

### 5.1 Core Concepts

- **RTO (Recovery Time Objective):** target duration to restore a function after an incident.
- **RPO (Recovery Point Objective):** maximum acceptable data-change loss when reverting to a recovery point.
- **MTTD (Mean Time To Detect):** average time to detect incidents.
- **MTTR (Mean Time To Restore/Recover):** average recovery duration, with its exact definition stated in reporting.
- **Minimum service level:** functions that must still operate before full DR finishes—e.g., read APIs with valid JWTs, capturing Leaver events, emergency locking of compromised accounts.

Suppose login RTO is 30 minutes, yet outage detection, regional cutover approval, standby startup, and login validation together take 50 minutes. The architecture fails RTO even though the standby runs cleanly once started. Measure the **end-to-end timeline** in game days.

### 5.2 RTO/RPO Must Be Per-Function

| Capability | Target to Define | Accompanying Safety Condition |
|---|---|---|
| Workforce login | Time to restore valid SSO transactions | Accurate MFA, issuer, sessions, and account states |
| Workload token issuance | Ability to obtain fresh tokens per service SLA | Workload trust/scopes remain bounded |
| Directory writes | Time to reopen create/modify/disable | Disabled states do not revert post-failover |
| Joiner provisioning | Maximum backlog age | No duplicate SaaS accounts |
| Mover/Leaver revocation | Execution deadline per target | No stale permissions past mandated deadlines |
| RBAC/ABAC policies | Time to serve sufficiently fresh policies | Fail closed on sensitive operations when stale |
| Auditing | Acceptable log loss and replay time | Decisions and emergency actions remain traceable |
| Management plane | Time until operators hold recovery access | Break-glass enforces authentication and auditing |

**Database RPO alone cannot describe Leaver risk.** A 10-minute-old snapshot may keep an account active despite a termination effective 2 minutes ago. Security may mandate losing **zero critical revocation decisions**, achieved via durable independent journals/authoritative sources and pending-state enforcement.

### 5.3 Example Recovery Budget

A hypothetical 30-minute RTO might allocate across phases:

| Phase | Illustrative Budget |
|---|---:|
| Detection and triage | 5 minutes |
| Decision, approval, and opening admin path | 5 minutes |
| Technical startup/regional failover | 8 minutes |
| Consistency, keys, identity, and security checks | 7 minutes |
| Open traffic and verify | 5 minutes |
| **Total** | **30 minutes** |

This is a planning example only, not a universal standard. If security checks fail, never cut corners by skipping verification of revoked permissions.

## 6. Choosing a DR Architecture: Cold, Warm, Hot, and Active-Active

| Topology | Characteristics | Advantages | IAM Challenges |
|---|---|---|---|
| **Cold standby** | Rebuild infrastructure/data from backups upon failure | Generally lower running cost | Long RTO; relies on restoring keys, configs, DNS, JML replay |
| **Warm standby** | Partially prepared backup environment syncing state/configs | Faster recovery than cold | Must prove data, session, and key freshness |
| **Hot standby / active-passive** | Secondary region ready to take traffic on failover | Potentially short RTO | Split-brain, replica lag, credential/session continuity |
| **Active-active** | Multiple regions serving concurrently | Tolerates regional loss, reduces cutover time | Consistency, conflicts, partitions, disable states, and role removals |

Exact terms and SLAs vary by provider. **Two regions do not guarantee DR success** if both share one management tenant, one KMS, one DNS, or one single JML source.

### 6.1 Failure Domain Boundaries

Analyze simultaneous losses of:

1. Availability zone hosting IdP instances and the primary database.
2. Entire region including KMS endpoints, object storage, or load balancers.
3. Entire IdP tenant or managed directory service.
4. Internal network/corporate VPN and DNS.
5. Shared cloud/account management plane or PAM.
6. External MFA/federation providers and incident communication channels.

A "backup IdP" in region B that still calls region A's directory will not survive a full loss of A. Test **end-to-end authentication paths**, not just node liveness.

### 6.2 Which Data Must Sync Across Regions?

- Accounts, lifecycle state (ACTIVE/DISABLED), groups/roles, attributes, and versions.
- IdP realm/tenant configs, clients, federation trusts, SAML metadata, OIDC issuers.
- Signing keys and encryption material per KMS/HSM-supported mechanisms.
- Session/refresh token state if architecture genuinely needs continuity; never resurrect revoked sessions.
- RBAC/ABAC policies and resource server configurations.
- Event journals, SCIM mappings, retry state, deduplication keys, and audits.

Not everything needs active-active sync. For short-lived sessions, organizations may opt to **force re-authentication** after failover instead of complex session synchronization, provided RTO and UX remain acceptable.

### 6.3 OIDC/SAML Constraints During Regional Failover

- OIDC `iss` must be trusted by resource servers and `aud` must match the API; never alter or skip issuer checks.
- Public keys via JWKS must match the private signing key used by the active issuer.
- If hostname/issuer changes on failover, applications must pre-trust it, or use a stable issuer under supported design.
- For SAML, SPs need matching metadata/certificates and endpoints; keep checking signatures, audience, recipient, lifetimes, and replay.
- Redirect URIs, cookie domains, TLS, and DNS caching can break logins even after the standby IdP is healthy.

DNS failover alone will not solve key trust, client registrations, account mappings, or revocation state.

## 7. Security Invariants During IAM Failover

A **security invariant** is a condition that must hold even when functionality must degrade or stop:

1. Never permit access with tokens failing signature, issuer/audience, or expiration checks.
2. Never issue new sessions for accounts disabled per sufficiently fresh authoritative state.
3. Never re-grant revoked roles/groups due to event replays or reading stale replicas.
4. Privileged requests must present current permission proof per deadline/risk tier; lacking proof, **fail closed**.
5. Never shift tenant/identity bindings across issuers without verification.
6. Emergency credentials serve only approved recovery goals and are revoked post-incident.
7. Critical decisions are audited or durably buffered/reconciled if audit sinks fail.

### 7.1 The Stale Identity State Problem

At 10:00, directory A confirms disabling user U. Replica B still lists U as ACTIVE. At 10:01, A disconnects. Shifting login traffic straight to B lets U keep logging in. This is an **authorization correctness failure** despite fast availability recovery.

Applicable system-aligned controls:

- Identify the **authoritative write point** and latest version/watermark before cutover.
- Push revocations/disablements with high priority over journals or independent channels.
- Require sufficiently fresh data for privileged operations; temporarily restrict while replicas converge.
- Fence older writers so two sites do not accept conflicting edits.
- Post-cutover, reconcile states across directory, IdP, PDP, applications, and SCIM targets.

Never assume a directory product provides cross-region consistent reads or global versioning by default. Base verification on actual storage and replication semantics.

### 7.2 State Model of a DR Region

```mermaid
stateDiagram-v2
    [*] --> STANDBY
    STANDBY --> VALIDATING: Incident / test requested
    VALIDATING --> RESTRICTED: Infrastructure up, security reconciliation needed
    VALIDATING --> STANDBY: Criteria failed
    RESTRICTED --> SERVING: Keys + accounts/roles + policies pass gates
    RESTRICTED --> STANDBY: Untrusted data detected
    SERVING --> RECONCILING: New backlog / drift detected
    RECONCILING --> SERVING: Convergence verified
    RECONCILING --> RESTRICTED: Cannot guarantee permissions
    SERVING --> FAILBACK: Primary recovered and approved
    FAILBACK --> STANDBY: Sessions / data / routing complete
```

The diagram illustrates an orchestration state machine only. Specific systems must define explicit **guard conditions** per transition, approving owners, and rollback paths upon health or security regressions.

## 8. DR for JML: Preserving Desired State and Revocations

### 8.1 Joiner During Primary Outage

If HR confirmed a new hire while the primary directory or IdP cannot create the account, IAM should:

1. Persist the event in durable storage with event ID, stable subject ID, and effective time.
2. Track desired account/group state; clearly flag `PENDING_IDP`, `PENDING_DIRECTORY`, or `PENDING_TARGET`.
3. If the secondary region is an approved provisioning path, create accounts only after verifying identity bindings and authoritative state.
4. Use idempotency/lookups to avoid duplicate accounts when replaying after timeouts.
5. Reconcile actual state at the IdP and every SaaS target via SCIM.

Never create local/backup accounts unlinked from canonical identity merely to get around an outage.

### 8.2 Mover During Replication Lag

When transferring from Finance to Support, IAM may need to **remove** `finance-approver` before **adding** `support-agent`, per policy and risk. Failing over to region B before it receives the role removal lets the user hold both roles.

Required measures:

- Desired entitlements with versions/sequences or mechanisms determining latest state.
- Policy cache/JWT session invalidation per enforcement point capabilities.
- Prioritize revoking privileged permissions over non-urgent grants under overload.
- Inspect target apps directly rather than inferring from queue state.
- Restrict sensitive transactions while policy/group freshness remains unproven.

### 8.3 Leaver Is the Deciding Criterion for Cutover

In DR, **successful disablement at directory A** does not guarantee SaaS sessions, refresh tokens, or existing JWTs are revoked at APIs. Maintain a dedicated workflow:

1. Ingest Leaver events and persist them outside components vulnerable to the disaster.
2. Send disable/revoke to all reachable targets, prioritizing sensitive resources.
3. Use independent channels or restrictive policies to block access while primary/backup remain unconverged.
4. Label each target `CONFIRMED_DISABLED`, `PENDING_CRITICAL`, `RETRYING`, or `ESCALATED`.
5. After cutover/restore, replay by event ID and reconcile live state at every target.
6. Measure the **residual access window**, not just when the directory recorded the disable command.

A DR region **must not be deemed safe for all flows** merely because it can issue access tokens. Validating Leavers and revoked privileged roles is a required gate.

### 8.4 Pseudocode Protecting JML State Post-Recovery

```text
for subject in recovery_scope:
    desired = authoritative_jml_state(subject)
    restored = restored_region_state(subject)

    if desired is unknown:
        restrict_sensitive_access(subject)
        enqueue_manual_or_automated_reconciliation(subject)
        continue

    if restored.version < desired.version:
        apply_idempotently(desired, region="DR")

    for target in required_enforcement_targets(subject):
        reconcile_actual_with_desired(target, desired)
        record_confirmation_or_escalation(target)

    if subject.is_privileged and not security_checks_pass(subject):
        keep_privileged_actions_blocked(subject)
```

This is architectural pseudocode, not runnable implementation. `authoritative_jml_state` requires an independent trusted path or approved procedure when canonical sources lose connectivity; versions must align with system semantics rather than arbitrary client timestamps.

## 9. Key Management, Tokens, and Sessions in DR

### 9.1 JWT Signing Keys and JWKS

Resource servers trust only tokens signed by permitted issuers/keys. Prepare for DR:

- Ability to access or recover private signing keys as supported by KMS/HSM with proper permissions and auditing.
- Stable public-key/JWKS distribution to verifiers, handling key rotation and caches.
- Rules for pre-disaster issued tokens: remain valid until `exp` or require revocation due to risk?
- Refresh mechanism when encountering an unknown `kid`; never drop signature checks.
- Ability to revoke suspected-compromised keys under dedicated security procedures.

Never export private keys to uncontrolled stores or share one static secret across all apps to "rescue SSO."

### 9.2 Opaque Tokens and Introspection

With opaque tokens, APIs may depend on the authorization server via introspection. If the primary endpoint fails, use an approved failover endpoint or degraded policy with bounded TTLs and usage constraints. **Caching `active=true` creates a revocation-lag window**; never allow arbitrary requests indefinitely when introspection is down.

### 9.3 User Sessions and Refresh Tokens

Two approaches exist:

- **Session continuity**: consistently replicate session/refresh-token state, keeping valid sessions alive.
- **Reauthentication**: do not restore old sessions; require users to log in again via the DR region.

Choice depends on product, SLA, and sensitivity. Restoring older session snapshots can **resurrect logged-out/revoked sessions**. When security cannot be verified, reauthentication or controlled revocation is safer.

### 9.4 MFA and Certificates

DR must cover MFA providers, enrolled devices, passkeys/recovery methods, and challenge channels. Never disable MFA tenant-wide during provider outages. Backup methods must maintain appropriate assurance and independence from the broken dependency.

SAML signing certificates, OIDC client secrets, TLS certs, federation metadata, and redirect/ACS settings need inventories and recovery runbooks. Validate via **end-to-end logins**, not just HTTP 200 on health endpoints.

## 10. DR for Service Accounts and Automation

Workload identities and service accounts sit outside employee SSO yet often depend on the authorization server for fresh tokens.

Typical scenarios:

- Services holding valid JWT access tokens continue until `exp`; once the token endpoint drops, refreshes/new client credentials fail.
- Workload identity federation may depend on a separate issuer or trust chain from the workforce IdP.
- AD/Kerberos service accounts may fail to get new service tickets during DC/KDC outages.
- Recovery automation may need secrets, mTLS certificates, or cloud management-plane rights stored inside the broken system itself.

DR policies must specify owners, issuers, audiences/scopes, backup credential issuance, lifetimes, rotation, revocation, and auditing. Machine fallbacks must **never** be an unexpired, shared, all-powerful API key.

## 11. Break-Glass: Recovering Admin Access Before You Need It

If fixing SSO requires entering the IdP console, yet the console requires SSO through that broken IdP, operators face a circular dependency. Prepare **emergency access**:

- Emergency identities and independent authentication methods suited to the platform.
- Credential custody/escrow usable when primary SSO/PAM are down.
- Communication channels, incident records, and approval workflows that do not live solely inside the broken IdP.
- Least-privilege scope to fix critical systems, time boxing, alerts, and session audits.
- Session closure, credential revocation/rotation, and JML-aligned permission checks.

Break-glass must be **drilled during simulated loss of IdP, PAM, DNS, or networks**, because a backup admin sharing the broken MFA provider fails to recover anything.

This is not authority to skip token verification or authorization on business APIs. It applies strictly to designated personnel and resources in the rescue procedure.

## 12. IAM Disaster Recovery Runbook: From Incident to Cutover

### Phase A — Detection and Declaration

1. Observe synthetic OIDC/SAML logins, token endpoints, directory read/write, MFA, JWKS, policy engines, SCIM queues, and cross-region health.
2. Classify impact: node-only, site, region, data corruption, network partition, or suspected compromise.
3. Identify affected user cohorts/tenants/clients and workloads; separate new logins from active sessions.
4. Activate incident commander, IAM operator, infrastructure owner, and Security contact per severity.
5. Open communication and admin channels **independent of the broken SSO**; preserve evidence if intrusion is suspected.

### Phase B — Stabilization and Safety Preservation

1. Enable retry-storm protections/circuit breakers; throttle login retries and freeze non-urgent config changes.
2. Permit requests with valid JWTs/sessions **strictly within policy boundaries**.
3. Durably record JML events and flag Leavers/privileged role changes as high priority.
4. If permission sources lack freshness, temporarily restrict sensitive operations; never drop signatures, issuer/audience, or MFA to raise 200 rates.
5. Identify targets with independent revocation paths and execute immediately where possible.

### Phase C — Selecting the Recovery Path

1. Compare healthy topologies, recovery points, and data trustworthiness in the DR region.
2. Check directory/IdP replication lag, disabled states, revoked sessions, and policy versions.
3. Verify KMS/signing keys, OIDC/SAML trusts, DNS, TLS, MFA, directory/Kerberos, and E2E login capability.
4. Confirm break-glass access, operator readiness, and cutover approval.
5. Select full failover or limited/degraded service per predefined guard conditions and risk acceptance.

### Phase D — Failover / Restoration

1. Fence older writers if split-brain risk exists, per database/directory capabilities.
2. Restore in dependency order: network/DNS/TLS, key/data stores, directory, IdP/token service, policies, connectors, and auditing per actual topology.
3. Apply approved configs/issuers/trusts; never trust unvetted sources.
4. Replay/reconcile post-recovery-point JML events; prioritize disablements and role removals.
5. Run **positive and negative tests** before widening traffic.
6. Ramp traffic incrementally; monitor login/token/API errors, QPS, replication, queues, and security alerts.

### Phase E — Post-Cutover Verification

- OIDC authorization-code/refresh flows and SAML SSO complete properly per policy.
- Tokens issued from the DR region carry valid `iss`, `aud`, signatures, `exp`, scopes, and keys; forged tokens are denied.
- Leaver logins are rejected, Movers lack old permissions, and privileged users enforce policy-required step-up.
- Directory search/write, replication, and KDC/Kerberos operate where in scope.
- SCIM retries are idempotent, target states read back cleanly, and zero duplicate accounts occur.
- M2M workloads fetch new tokens without privilege escalation.
- Audits and incident logs capture full trails, or gaps are explicitly logged and handled.

### Phase F — Operating in DR Mode

1. Monitor backlogs, revocation lag, policy drift, and emergency accounts/sessions.
2. Curb ad-hoc config edits to ease failback, without ever blocking mandatory revocations.
3. Periodically check the primary site to ensure it does not independently accept conflicting writes.
4. Record timeline, actual RTO/RPO, security-correctness status, and approved exceptions.

## 13. Failback: Returning to Primary Is Another Data Migration

When region A recovers, never simply flip DNS back to A. While region B served traffic, new Joiners, Movers/Leavers, group edits, sessions, admin changes, and SCIM updates may have occurred.

### Safe Failback Procedure

1. **Declare primary fixed and trustworthy**, free of root-cause faults or compromise signs.
2. **Designate the current state authority**: active region B may hold changes newer than region A.
3. **Restore and converge** IAM data, directories, IdPs, keys, policies, JML journals, and connector mappings per supported semantics.
4. **Fence/coordinate writes** so both regions never accept inconsistent edits concurrently.
5. **Reconcile Leavers, Movers, credentials, and revocations**; never let stale ACTIVE from A overwrite newer DISABLED from B.
6. **Verify end-to-end** OIDC/SAML, tokens, sessions, APIs, SCIM, service accounts, and audits back through A.
7. **Shift traffic gradually**, monitor errors, and roll back if drift appears.
8. **Close emergency access**, review log gaps, and close the incident after confirming target states.

### Split-Brain and Event-Ordering Risks

Example during a partition:

- Region A records `U.DISABLED` for a Leaver.
- Region B receives an older `U.ACTIVE` event or an out-of-process enable action.
- On reconnection, "last message wins" reactivates user U.

Mitigate by defining authoritative write ownership, versioning/fencing, and per-state reconciliation rules. Never rely on unsynchronized client timestamps as absolute proof an event is newer.

## 14. Managing Recovery After a Security Incident

When IdP or directory compromise is suspected, DR adds **trust verification**:

1. Isolate exposed accounts/permissions and preserve evidence before resetting or restoring.
2. Identify a clean recovery point; the newest snapshot may contain attacker-created admins, roles, or compromised signing keys.
3. Operate through verified admin paths and credentials rather than suspect secrets.
4. Restore config/data into a controlled environment; audit policies, account bindings, MFA enrollments, and revoked credentials.
5. Rotate/re-key appropriately and invalidate affected tokens/sessions; notify resource servers/clients if trust/keys change.
6. Run security tests and full JML/SCIM reconciliation before reopening traffic.
7. Record forensic logs, compromise window, evidence, and risk acceptance decisions.

In ransomware or identity-tampering incidents, **green availability** does not mean safe. Rapidly restoring untrusted data can preserve attacker persistence.

## 15. DR Monitoring and Readiness

### 15.1 Metrics to Monitor

| SLI/Metric | Why It Matters | Example Alert Signal |
|---|---|---|
| Synthetic OIDC/SAML login success | Measures SSO UX directly | Logins failing across regions/clients |
| Token issuance/refresh success | Detects control-plane faults | Spike in `/token` 5xx/timeouts |
| JWKS fetch and unknown `kid` | Missing keys or broken rotation | New tokens rejected |
| Directory read/write and replication lag | Is identity data fresh enough? | Account disablements unconverged |
| JML backlog / oldest event age | Provisioning/revocation stalled | Leaver pending past deadline |
| Target-level revocation confirmation | Measures real permission removal | SaaS stays active despite IAM disable |
| Policy version/freshness drift | Prevents stale authorization | Admin roles differ from source of truth |
| Actual RTO/RPO | Evaluates recovery capability | Game day breaches targets |
| Backup age / restore test result | Proves usable recovery points | Backups pass job status but fail restore |
| Break-glass activation | Detects emergency privilege use | Login outside incidents or missing audit |
| Audit delivery lag/gaps | Restores traceability | Log sink stops receiving events |
| Split-brain/replication conflicts | Prevents contradictory IAM state | Two sources accepting writes on same object |

### 15.2 Readiness Score Is Not Just Replica Count

A DR readiness review may demand evidence of:

- Up-to-date dependency maps and owners.
- Compatible, version-controlled configs across regions/issuers/clients/keys.
- Integrity-checked backups and successful restore tests.
- Durable JML events with idempotent replay capability.
- Runbooks practiced against full primary loss, not just instance restarts.
- Break-glass, MFA, KMS, DNS, and networking operating independently when rescue is needed.
- Negative tests proving disabled users and revoked roles stay blocked.

A two-region deployment that has never tested logout, Leavers, and key rotation during failover still carries **unverified DR risk**.

## 16. Game Day: Testing IAM DR

Drills require authorized scope, test environments or risk controls near production, accountable owners, stop conditions, and rollback procedures.

| Scenario | Test Objective | PASS Condition |
|---|---|---|
| Loss of one IdP instance | HA and client retries avoid cascading faults | New logins finish on target; policies hold |
| Loss of entire IdP region | DR cutover within RTO | E2E SSO via secondary region; accurate issuer/keys |
| Loss of directory write path | Separate read availability from JML updates | Pending Leavers alerted; independent revoke paths used |
| Partition between two regions | Prevent split-brain and stale entitlements | No disabled accounts or revoked roles reactivated |
| Loss of JWKS endpoint while verifiers hold cache | Bounded offline token checking | Valid tokens accepted; unknown `kid`/bad signatures denied |
| Key rotation during failover | Compatible public/private keys | Verifiers reject untrusted tokens |
| Loss of MFA provider | No blanket MFA bypass tenant-wide | Only pre-approved fallback operates |
| SCIM target offline during Leaver | Replay and target confirmation | Never marked COMPLETED without real disablement |
| Restore from pre-Leaver snapshot | Preserve security invariants | Leaver disabled post-reconcile; no old admin rights |
| Primary returns after DR operation | Consistent failback | JML and groups/policies converge; no split-brain |
| Simultaneous PAM/SSO outage | Independent break-glass | Authorized operator reaches console with audit and time box |
| Audit pipeline down | Evidence recovery | Durable log buffering/replay or explicitly tracked gap |
| Suspected signing key compromise | Security DR | Untrusted keys/tokens handled; no reckless trust widening |

### 16.1 End-to-End Practice Exercise

Suppose a test environment has IdP A, IdP B, dual-region directories, a JWT-validating gateway, and two SaaS targets:

1. Place a group of test users in normal state, including simulated Joiner, Mover, and Leaver accounts.
2. Trigger a `Mover` event revoking `payment-approver`; trigger a `Leaver` event with an explicit effective time.
3. Intentionally induce replication lag from A to B within test scope.
4. Simulate region A unavailability; declare DR with an incident ID.
5. Verify B neither re-grants `payment-approver` nor allows the Leaver to log in.
6. Confirm valid JWTs are served per policy while invalid signatures or issuers are denied.
7. Check SCIM target status; pending events must retry/reconcile by version.
8. Restore A, drill failback with fencing, and verify latest snapshots/desired state.
9. Close break-glass, revoke temp sessions/credentials, and inspect audits.
10. Document actual RTO/RPO, residual access durations, runbook gaps, and improvements.

### 16.2 Acceptance Criteria

A drill **PASSES** when:

- Prioritized functions meet defined RTO/RPO **or** deviations are accurately reported as missed targets.
- Security negative tests pass: disabled users, revoked roles, invalid tokens, and tenant mismatches are denied.
- Zero critical JML events are lost or marked complete without target evidence.
- Zero uncontrolled conflicting writes occur; failback converges and audits are traceable.

**Never mark a drill PASS merely because logins succeeded.** Mis-granting permissions during failover can be worse than downtime.

## 17. Common Mistakes

**"Having backups equals having DR."** Without key recovery, networking, consoles, runbooks, and operators, copies alone do not restore functionality.

**"DNS failover is enough to switch IdP regions."** Issuers, JWKS, certificates, client registrations, sessions, and directory data may still mismatch.

**"Active-active is always better than active-passive."** Consistency complexity and split-brain can corrupt disable/role states. Match topology to what you can control and test.

**"Region B is healthy, so all users are safe."** A healthy but lagging replica can still let Leavers log in.

**"JWT caching lets us keep serving forever until the IdP comes up."** Expired or bad-signature tokens must still be denied; dynamic permissions may demand fresh data.

**"Restoring a snapshot finishes offboarding."** Pre-Leaver snapshots can resurrect active accounts; replay and target readback are mandatory.

**"During DR, temporarily turn off MFA and token checks."** That is authentication bypass, not valid recovery.

**"Bring primary back the instant region A responds to ping."** Synchronize data, fence writers, verify key trust, audit, and reconcile JML before failback.

**"Audits can be reconstructed from memory post-incident."** Maintain durable/independent logging, correlation IDs, and clear marking of any evidence gaps.

**"The newest backup is always clean."** After compromise, the latest recovery point may hold backdoors or rogue privileged accounts.

**"No need to drill because our vendor has a high SLA."** A single component's SLA does not prove end-to-end SSO, provisioning, and authorization meet RTO.

## 18. Preparation and Response Checklist

### Before a Disaster

- [ ] Dependency map covering IdP, directory, MFA, DNS, KMS, SSO, SCIM, RBAC/ABAC, and auditing?
- [ ] Separate RTO/RPO per login, tokens, provisioning, revocation, policy, and management plane?
- [ ] Failure domains, topology, and replication/split-brain safeguards defined?
- [ ] Backups verified for integrity, encryption, retention, and restore/key recovery?
- [ ] Durable JML journal, idempotency, and target-level reconciliation in place?
- [ ] Compatible issuer/key/federation configurations ready for failover?
- [ ] Independent break-glass path and out-of-band incident communications ready?
- [ ] Game days tested both positive and negative security cases?

### During a Disaster

- [ ] Scope confirmed and classified as outage, corruption, or compromise?
- [ ] Authentication/authorization invariants upheld; never expanding privileges for missing data?
- [ ] Leavers and privileged role revocations prioritized; pending states clearly tracked?
- [ ] Trustworthy DR recovery point/region chosen with keys and freshest data verified?
- [ ] Older writers fenced where needed; split-brain checked before cutover?
- [ ] End-to-end login, tokens, policies, SCIM, service accounts, and audits tested?
- [ ] Traffic opened incrementally per verified cohort, tracking RTO and security correctness?

### After Recovery

- [ ] Joiner/Mover/Leaver, groups/roles, MFA, sessions, and SCIM targets reconciled?
- [ ] Planned failback with version/freshness checks and trust verification?
- [ ] Emergency access revoked, credentials rotated if needed, temporary sessions closed?
- [ ] Residual access window and any audit gaps documented?
- [ ] Actual RTO/RPO, root cause, and lessons documented; game days/runbooks updated?

## 19. Questions and Practice Exercises

### Case A — Fast Failover Reopens Leaver Access

IdP A fails at 10:00. Replica B only holds updates up to 09:55. HR recorded an employee departure at 09:58 and IdM A disabled the account. After failover, the user can still log in at B.

**Task:** State the violated security invariant, data needing reconciliation before cutover, and mitigations if the replica lacks sufficient freshness.

*Hint:* Durable Leaver journal, revocation priority, watermark/version, fail-closed for sensitive actions, and target confirmations.

### Case B — Servers Ready, Signing Keys Missing

The standby region has the database and IdP config, but cannot reach signing keys in the primary region's KMS. Resource servers reject all new tokens with `unknown_kid`.

**Task:** Explain why this is a DR dependency failure, propose a key recovery/rotation procedure, and list negative tests that must not be skipped.

*Hint:* KMS/HSM independence, private/public key trust, `iss`/`aud`, JWKS distribution, and incident auditing.

### Case C — M2M Breaks After 15 Minutes

A group of services uses client credentials with short-lived access tokens. During the first 15 minutes of an IdP outage, API calls succeed, then start returning 401.

**Task:** Analyze the dependency path and pick an appropriate DR/fallback design without creating a shared all-powerful secret.

*Hint:* Token issuer, issuance endpoint, workload identity, certificate/secret recovery, scopes, and failover tests.

### Case D — Primary Returns with Stale Data

Region B processed 12 Joiners, 5 Movers, and 3 Leavers during DR. Region A comes back online holding pre-disaster data. An operator wants to switch DNS back to A right away.

**Task:** Write the failback steps, specify conditions blocking traffic opening, and explain how to prove all state has converged.

*Hint:* Source of truth, fencing, replay/idempotency, versioning, sessions/keys, and SCIM target readback.

### Case E — Healthy Replica Suspected Compromised

An anomalous admin account appears in both A and B prior to the outage. The newest backup also contains that account. Operations proposes restoring immediately because users cannot log in.

**Task:** Contrast infrastructure DR with post-compromise DR; identify recovery points, credentials, and evidence to inspect.

*Hint:* Containment, clean recovery, forensic evidence, rotate/revoke, and negative permission tests.

## 20. Key Takeaways

**IAM disaster recovery** is the capability to restore **the full chain of authentication, authorization, identity lifecycle management, and auditing** to accurate operation after a disaster. Backups and HA are components of the solution, not the entire solution. Effective DR requires understanding dependencies, choosing appropriate topologies, maintaining independent admin access, protecting signing keys, and testing real RTO/RPO. Above all, every restore, failover, and failback must reconcile **Joiner–Mover–Leaver**—especially **Leaver disablements and privileged role revocations**—before declaring the system safely recovered.
