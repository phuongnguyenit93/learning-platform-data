# Directory Outage: Responding When the Identity Store Is Unavailable

## 1. What Is a Directory and Why Does Its Outage Affect All of IAM?

In **Identity and Access Management (IAM)**, a **directory** is the service that stores, looks up, and in many architectures authenticates identity information: accounts, stable identifiers, groups, attributes, active/disabled states, and organizational relationships. Common implementations include:

- **Active Directory Domain Services (AD DS)**: the directory used in Windows environments, providing LDAP, Kerberos, domain controllers (DCs), policies, and related services.
- **OpenLDAP or other LDAP directories**: store objects and attributes, serving LDAP operations such as search/bind/modify.
- **Managed directories** in cloud infrastructure: provide directory functionality with provider-specific availability mechanisms, backups, operational limits, and SLAs.
- **An IdP's internal identity store**: some IdPs store identities directly inside their own database; they do not necessarily depend on LDAP/AD on every login.

A **directory outage** is a situation in which the directory cannot reliably answer required operations within committed timeframes. It may involve total loss of connectivity, loss of write capability only, severely slow searches, a domain controller going down, DNS discovery failure, stalled replication, or inconsistent data across replicas.

In the **Joiner – Mover – Leaver (JML)** lifecycle model, the directory typically sits along the path from identity verification to account and permission management:

1. **Joiner**: create identity, create account, set initial state and groups, sync to IdP/applications.
2. **Mover**: update department, role, memberships, and attributes used for **RBAC/ABAC**.
3. **Leaver**: disable account, remove groups/roles, block logins, and coordinate session/token/credential revocation across other systems.

A directory outage can block all three flows. However, the impact must be verified per application: not every IdP queries LDAP online on every login, and not every API needs to read the directory on each request.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish a **directory outage**, an **IdP outage**, and **provisioning/SCIM** failures.
2. Identify the impact of search, bind, modify, replication, and DNS/Kerberos failures across authentication and authorization flows.
3. Design replicas, failover, caching, queues, and reconciliation with clear security boundaries.
4. Prioritize Leavers and privileged permissions when identity data is inconsistent.
5. Perform diagnostics, recovery, and testing without trading security for availability.

## 2. Directory, IdP, HR Source, and Applications Are Distinct Layers

The **HR system** is usually the source of truth for employment relationships (who joins, transfers roles, or leaves). The **directory** may be the source of truth for domain account state and group memberships. The **IdP** authenticates users and issues authentication assertions/tokens to applications. **SCIM** propagates accounts/groups to target systems. The **Resource server** enforces permissions on requests. Exact boundaries vary by organization; never assume one system is authoritative for every attribute.

```mermaid
flowchart LR
    HR["HR: JML events"] --> ORCH["IAM Orchestrator"]
    ORCH --> DIR["Directory / AD / LDAP"]
    ORCH --> Q["Queue + SCIM provisioning"]
    DIR --> IDP["IdP / SSO / MFA"]
    IDP --> APP["Applications / Sessions"]
    APP --> API["API / Resource Server"]
    Q --> SAAS["SaaS / target apps"]
    DIR -. "groups / attributes" .-> PDP["RBAC / ABAC / PDP"]
    PDP --> API
    ORCH --> AUDIT["Audit / SIEM"]
    DIR --> AUDIT
    API --> AUDIT
```

The diagram shows an example architecture. In practice, applications may access the directory directly, the IdP may use an internal identity store, and SCIM may synchronize from or to the directory. During an incident, map the **actual dependency path** rather than assuming every arrow applies.

### Directory Operations Have Different Availability Requirements

| Operation | Example | If Unable to Execute |
|---|---|---|
| **Search / read** | Look up user by ID, fetch memberships/attributes | Cannot locate accounts or policies rely on stale data |
| **Bind / authentication** | LDAP bind with user credentials | Logins may fail if dependent on direct bind |
| **Write / modify** | Create account, change groups, disable user | JML stalls even while search queries continue succeeding |
| **Replication** | Propagate changes across DCs/replicas/regions | May read stale state or revert disablement effect |
| **Directory discovery** | DNS SRV, site-aware DC selection | Clients cannot find servers even while some DCs are healthy |
| **Kerberos / KDC** | Request tickets for domain logon | Can affect Windows logon, service auth, and Kerberos SSO |
| **Group/attribute synchronization** | Sync memberships to IdP, SaaS, or PDP | RBAC/ABAC may authorize using stale information |

**Read availability** and **write availability** must be measured separately. A directory returning searches in 200 ms normally can still have blocked writes, preventing Leaver requests from taking effect.

## 3. Common Forms of Directory Outage

### 3.1 Loss of a Single Domain Controller or LDAP Node

Clients can switch to another replica if discovery, connection pools, certificates, and configuration allow. If clients hardcode a single hostname/IP, losing one server becomes an outage even when the rest of the cluster is healthy.

In AD DS, a domain controller provides more services than LDAP. Monitor DNS, Kerberos, Netlogon, Global Catalog (if used), replication dependencies, and system time.

### 3.2 Loss of an Entire Availability Zone/Region or Network Path

Multiple replicas in the same zone, on the same switch, sharing the same storage, operational service account, or DNS infrastructure still share a single point of failure. Connectivity between regions can partition: each side serves part of the traffic while identity state diverges.

### 3.3 Directory Remains Readable but Cannot Accept Writes

For example, backend storage switches to read-only or the write leader becomes unavailable. Group lookups still work and existing logins may remain unaffected, but **Leaver disablement**, role changes, or attribute updates fail. This is often hard to detect if health checks only run simple searches.

### 3.4 Replication Lag or Divergent Data

DC A receives a disable command while DC B has not; a client fails over to B and sees `enabled=true`. For attributes used in ABAC or sensitive permission groups, reading a lagging replica can cause **stale authorization**. Measure lag, versions, and convergence rather than merely counting live nodes.

### 3.5 DNS, Certificate, TLS, or Time Synchronization Failures

The directory itself may be healthy while clients cannot reach the endpoint due to incorrect/expired DNS SRV records, TLS handshake failures from certificates, firewall-blocked ports, or clock skew causing Kerberos to reject tickets. Do not assume "database down" upon first seeing timeouts at the IdP.

### 3.6 Changes to Schema, ACLs, Bind Account Passwords, or Policies

A bad configuration change can strip the service bind account's search permissions, cause filters to miss users, or trigger authorization errors on modify operations. This is a **logical failure of the directory service**: adding replicas will not fix it. Change logs and tested rollback procedures are required.

### 3.7 Suspected Directory Compromise

If unauthorized changes to admin accounts or directory data are suspected, restoring availability immediately by bypassing checks or switching to an untrusted replica can widen the blast radius. Coordinate with Security/Incident Response to identify clean systems and restrict authentication paths during investigation.

## 4. Specific Impacts on Authentication and Access Control

### 4.1 Login via LDAP Bind

An application or IdP may authenticate by locating the user and then executing an LDAP bind with user-supplied credentials over a secure connection. If the directory is unresponsive, new logins typically fail. If the user entered a wrong password, that is a legitimate denial; distinguish this from timeouts or directory errors.

Common errors:

- **Timeout / unavailable**: unable to establish a connection or receive a response.
- **Invalid credentials**: bind rejected; may result from wrong password, locked user, broken bind account config, or product-specific states.
- **No such object**: mismatched base DN/filter or object not yet present on that replica.
- **Insufficient access rights**: service account lacks required read/write permissions.

Never automatically translate a "directory unavailable" error into "incorrect password"; this obscures diagnosis and encourages users to keep retrying repeatedly.

### 4.2 Kerberos / AD DS Logon

In Active Directory environments, the **Key Distribution Center (KDC)** on domain controllers issues Kerberos tickets. Outages can affect domain logons, obtaining new tickets, and service authentication. Some **still-valid tickets** or credential caches may let certain tasks continue depending on device, policy, server, and exact flow.

Distinguish clearly:

1. Being able to log into a workstation with **cached interactive credentials** where policy permits.
2. Being able to obtain new **Kerberos TGT/service tickets** from a DC.
3. Being able to access network resources requiring fresh tickets, updated groups, or current authorization checks.

These three are not equivalent. Cached workstation logon does not prove that updated permissions or account disablement have been enforced on network services.

### 4.3 SSO via OIDC/SAML

If the IdP requires the directory on **every authentication**, a directory outage can trigger a login outage. If the IdP maintains its own identity store, syncs in batches, or relies on active SSO sessions, impact may be smaller. Check:

- Does the IdP query the directory at login, new token issuance, refresh, or only during provisioning?
- Are user status/groups fetched from the directory online or from an internal copy?
- Are group claims embedded into tokens at issuance or queried later?
- Does the application maintain its own session or force reauthentication per request?

**Do not infer identity correctness from IdP health endpoint availability.** Logins may succeed while groups/attributes are stale.

### 4.4 APIs with JWT or Opaque Access Tokens

APIs validating JWTs locally via signature, `iss`, `aud`, `exp`, and scopes can keep running when the directory is unavailable, provided they do not need online directory/PDP queries. However, tokens issued before a Mover/Leaver event occurred may carry stale permissions.

APIs relying on opaque token introspection or a policy engine needing the directory per request may fail. Caching introspection/groups/attributes reduces synchronous dependency but increases delay in applying permission changes. For sensitive requests, enforce **fail closed** when mandatory state cannot be verified.

### 4.5 SCIM and Target Application Data

SCIM does not necessarily require the directory as a runtime component for every transaction. A client can still send commands to SaaS if IAM orchestration holds desired state and independent credentials. Conversely, if SCIM jobs must read groups/attributes from the directory before running, a backlog will build.

Do not conflate **directory replication**, **IdP sync**, and **SCIM propagation** into one clock: each hop has its own latency, retries, and completion evidence.

## 5. Impact Model Across Joiner – Mover – Leaver

### 5.1 Joiner: Unable to Create Identities/Accounts

Example flow:

```text
HR confirms new employee
  -> IAM normalizes employeeId and attributes
  -> directory creates account / assigns groups
  -> IdP enables authentication
  -> SCIM provisions user and permissions in SaaS
  -> reconcile results per target
```

If the directory denies writes, IAM must **persist the event to durable storage** and clearly record `PENDING_DIRECTORY` status. Workers can run bounded retries when the directory recovers; stable identifiers/idempotency must be used to avoid creating duplicate users after timeouts when the prior request's outcome is unknown.

**Principle:** report "account created" only after verifying the object actually exists with the correct ID and attributes. Never create temporary accounts lacking linkage to HR/source of truth merely to bypass an outage.

### 5.2 Mover: Group/Attribute Drift Creates Excess Privilege Risk

For example, an employee transfers from **Finance** to **Support**:

- The `finance-approver` group must be revoked at the effective time.
- The `support-agent` group may be granted after condition checks.
- The `department` attribute used for ABAC must be updated.
- IdP/group sync/SCIM targets must converge to the new state.

If only one replica receives the role removal while another still returns old memberships, a policy engine may continue allowing Finance resources. If SaaS apps maintain independent sessions, excess privilege can also persist outside the directory.

Therefore, the system must track **desired state vs actual state**, event versions, and confirmation status across each enforcement point. For privileged roles, temporarily blocking risky transactions while memberships remain inconsistent may be warranted per approved policy.

### 5.3 Leaver: The Most Critical Problem of a Directory Outage

When an employee departs, **you cannot simply wait for the directory to recover before thinking about revoking access**. A safe handling approach depending on architecture may include:

1. Durably persist the Leaver event with effective time, stable subject, and per-system deadlines.
2. Send account disablement to the directory if a write path remains available; read back from an appropriate path to confirm.
3. Concurrently trigger revocation at the IdP, sessions, refresh tokens, SaaS, and admin systems if those paths are **truly independent** of the failing directory.
4. Record per-target state as `CONFIRMED_DISABLED`, `PENDING`, `RETRYING`, or `ESCALATED`; never mark "completed" just because a queue accepted the message.
5. If a target fails to confirm within the security deadline, escalate urgently to the owner under incident procedures.
6. After recovery, reconcile identity, memberships, credentials, sessions/tokens, and audits; measure the actual **residual access window**.

If applications still accept existing JWTs or local sessions, disabling the account in the directory **does not automatically invalidate those access credentials**. Design per-system revocation mechanisms: short token TTLs, session invalidation, event-driven denylists, account status checks for sensitive resources, or bounded degraded modes.

### 5.4 Service Accounts, Bind Accounts, and Workload Identity

Service accounts may be objects in the directory, bind accounts used for LDAP lookups, or independent workload identities. Distinguish carefully:

- **Bind account** locked or expired secret: all applications using that account for directory lookups may fail simultaneously, even when the directory is healthy.
- **Domain-based service account**: may depend on AD/Kerberos for fresh tickets and permission checks.
- **Workload identity not using the directory**: may be unaffected by a directory outage.

To shrink blast radius, use per-application identities, least privilege, controlled secret rotation, expiration monitoring, and product-supported redundancy. Never share one high-privilege bind account across all systems.

## 6. Differences Between Write, Read, Replication, and Authorization Failures

Suppose at time `T1`, IAM wants to disable user `U`. Three quantities must be tracked:

- **Desired state**: IAM has recorded `U.disabled=true` per HR decision.
- **Committed directory state**: a write endpoint has acknowledged the change per directory guarantees.
- **Enforced state**: services making access decisions have observed the new state and blocked the user.

The three states do not necessarily transition simultaneously. For instance:

```mermaid
sequenceDiagram
    participant HR as HR
    participant IAM as IAM Orchestrator
    participant A as Directory replica A
    participant B as Directory replica B
    participant P as IdP / Policy
    HR->>IAM: Leaver(U), version=42
    IAM->>IAM: Persist desired=DISABLED
    IAM->>A: Modify U (disable)
    A-->>IAM: Write acknowledged
    Note over A,B: Replication delayed / partition
    P->>B: Read U.status
    B-->>P: ACTIVE (stale version 41)
    Note over P: Risk of auth/authz based on stale data
    A-->>B: Replicate version 42 upon recovery
    IAM->>B: Reconcile actual state
    B-->>IAM: DISABLED (version 42)
```

This is a logical example to illustrate the risk, not an exact replication/version format of any specific product. Do not assume every directory supports read-after-write across replicas, cross-region transactions, or global ordering across all objects.

### Security Invariant to Preserve

For a recently disabled account:

> Once the system has reported revocation complete per contract, every enforcement point within the committed scope must reject invalid sessions and permissions within the defined deadline.

Maintaining this invariant during partitions/failover requires suitable mechanisms such as **routing reads to sufficiently fresh sources**, checking replication watermarks, fencing old writers, temporarily denying sensitive operations if replicas have not converged, and post-failover reconciliation. Implementation depends on AD DS, LDAP servers, and downstream systems.

## 7. Designing a Fault-Tolerant Directory

### 7.1 Replicas by Failure Domain

Do not just add more nodes. Evaluate:

| Dependency Layer | Example Failure | Mitigation |
|---|---|---|
| Node/VM | DC or LDAP process crashes | Multiple independent instances, health checking |
| Zone/site | Entire zone or internal network lost | Replicas in separate failure domains, redundant network paths |
| Storage/database | Disk I/O error, read-only storage | Storage monitoring, backups, appropriate failover |
| DNS/discovery | Wrong SRV records, clients stick to old DC | Redundant DNS, proper client discovery, tested TTLs and caches |
| TLS/certificate | Expired cert, untrusted chain | Certificate lifecycle, pre-expiry alerts, mTLS/LDAPS testing |
| Clock/Kerberos | Large skew, KDC unavailable | Reliable time sync and ticket issuance checks |
| Service credential | Bind account locked or password changed | Dedicated accounts, secret rotation, alerts, recovery runbooks |
| Replication | Stale group/disabled flags | Measure lag, convergence, reconciliation, and bounded failover |

For **AD DS**, design multiple DCs, sites/subnets, and DNS matching topology; check Global Catalog needs and handling of special roles (if any). For **other LDAP directories**, verify multi-master/single-writer semantics, leader election, replication sync, and conflict resolution. One pattern does not automatically fit every product.

### 7.2 Client Connections and Failover

Clients can use service discovery or a trusted endpoint list with connection pools that evict failed connections. When switching servers, preserve:

- **TLS verification** for hostnames/certificates; never disable certificate validation.
- Authentication/bind with the proper account and permissions; never use an admin account as a default fallback.
- Sensible short timeouts, retries with **exponential backoff + jitter**, and capped retry counts.
- Circuit breakers, capacity controls, and dashboards to prevent retry storms.
- Separation of network errors, credential errors, and authorization errors; do not treat every connection failure as a reason to switch accounts.

When a client writes data, verify retry semantics: the previous command may have executed even if the client timed out before receiving the response. Read back state before deciding to retry to avoid duplicates or wrong updates.

### 7.3 Read Replicas and Caching

Replicas/caching help searches/reads at a consistency cost:

- Display names or low-sensitivity attributes can tolerate longer TTLs.
- Access groups and account status must have explicit synchronization deadlines.
- Privileged actions may require a sufficiently fresh source or fail closed when freshness cannot be verified.
- Invalidation/revocation events must be tracked until applied, not merely emitted.

**Never cache "user enabled" indefinitely.** A cache going stale right during a Leaver event can turn a directory incident into an unauthorized access window.

### 7.4 Fallback Modes and Break-Glass

If admin SSO or domain accounts depend on the broken directory, operators can lose the ability to fix the system. Establish a **break-glass** path independent of the components expected to fail, with appropriate strong MFA, minimal scope, secure credential custody, monitoring, and drills. Never use unaudited, high-privilege shared accounts.

Independence must be **verified in practice**. A backup account that still binds to the disconnected directory will not help recovery.

## 8. Safe Failover When Identity Data Is Not Yet Synchronized

A conditional procedure is recommended:

1. **Identify the current write source** and healthy, reachable replicas.
2. **Prove critical data freshness**: account disablements, group removals, privileged role changes, service credential revocations.
3. **Verify consistency/fencing** so two sides do not accept conflicting changes in a split-brain scenario.
4. **Select permitted operations**: low-sensitivity read/search may resume first; keep privileged operations restricted until certainty is established.
5. **Switch clients via supported paths** and verify DNS/discovery, TLS, bind, search, write, Kerberos, and IdP login.
6. **Reconcile** across all replicas and target systems before closing the incident.

### Active-Active Does Not Mean Instant Consistency

A system with multiple writable replicas must still resolve:

- Attribute or group membership conflicts during concurrent edits.
- Event ordering when one replica receives `disable` and another receives `enable`.
- Old changes reappearing after a partition heals.
- Applications reading the nearest replica despite replication lag.

For security-significant states such as **disabled user**, define write ownership and conflict resolution rules before an incident. Uncontrolled "last write wins" can reactivate a revoked account.

### Restoring from Backup

Backups are the last line of defense when the directory suffers data loss or logical corruption. Restore procedures must follow product- and topology-specific guidance, ensuring:

- Clear recovery scope (node, object, domain, forest/cluster).
- Awareness of post-backup state that must be preserved, especially disable/privilege-removal events.
- Replication verification after restore before resuming sensitive workloads.
- A JML journal/audit available to replay changes in proper order/version when needed.
- Never losing or reactivating Leaver accounts due to an older snapshot.

With AD DS, **authoritative/non-authoritative restore** and forest recovery have specific rules. Never run restore/replication commands ad hoc without a designed, rehearsed runbook.

## 9. Diagnostics When Directory Failures Are Reported

### 9.1 Identifying Which Layer Failed

Check systematically from the outside in:

1. **User impact**: where are SSO logins, domain logons, app access, SCIM, and permissions failing?
2. **Naming and network path**: DNS resolution/SRV, routing, firewalls, proxies, site/region loss.
3. **TLS and connectivity**: LDAPS/StartTLS endpoints, certificates/chains, socket timeouts, connection pools.
4. **Directory protocol**: does bind succeed? Are base/filters right? Do modifies work? Does the KDC issue new tickets?
5. **Data**: does the user exist, are `disabled`/groups accurate, which replica is answering, what is replication lag?
6. **Integrations**: does the IdP use the directory online or internal sync? Do SCIM/policy engines have backlogs?
7. **Recent changes**: schema, ACLs, bind secrets, certificates, DNS, group policies, firewalls, deployments.

### 9.2 Symptoms and Interpretation

| Symptom | Possible Causes | Additional Checks |
|---|---|---|
| TCP timeout to LDAP server | Network, service down, firewall, wrong endpoint | DNS, routes, ports, node health |
| TLS handshake failure | Cert/hostname/chain/TLS version | Client certificates and trust store |
| LDAP bind invalid credentials | Wrong password, locked account, rotated/locked bind account | Cross-check with a test account and audits |
| Search returns 0 results | Wrong filter/base DN, replica lag, object moved/deleted | Query a fresh source and compare DNs |
| Search succeeds, Modify fails | ACLs, read-only node, backend write issue, constraints | Result codes, audits, writer status |
| One DC reports user active, another disabled | Replication lag, conflict, or stale read | Replication health, valid timestamps/versions |
| Kerberos fails while LDAP search works | KDC, DNS, time skew, SPN | KDC logs, DNS/time, and Kerberos flows |
| IdP login fails while directory search works | MFA, IdP config, client mapping, auth policy | Trace IdP step-by-step |

Do not log user passwords or service account secrets for debugging convenience. Use a least-privilege **test identity** and correlation IDs, and protect personal data in logs.

### 9.3 Safe Read-Only Diagnostic Commands (Examples)

On a host with appropriate tools, check AD DNS SRV records:

```bash
# Domain below is example data only.
dig SRV _ldap._tcp.example.org
dig SRV _kerberos._tcp.example.org
```

A read-only LDAP query over LDAPS prompting interactively for the password:

```bash
ldapsearch -x \
  -H ldaps://directory.example.org \
  -D "uid=iam-observer,ou=svc,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" \
  "(uid=test-user-001)" dn
```

**Note:** DN/base/filter above are illustrative only. `-x` uses simple bind; TLS and certificate validation must be enforced properly. Depending on the product, service account DN and user lookup attributes may differ. Never test with real user accounts or overly broad admin accounts unnecessarily.

In Windows/AD DS environments, operators can use diagnostic tools:

```powershell
# Read-only examples: locate DC and summarize replication.
nltest /dsgetdc:example.org
repadmin /replsummary
dcdiag /q
```

Appropriate permissions and tools are required. `repadmin`/`dcdiag` output must be interpreted according to domain/site topology; do not run replication-altering commands before identifying the root cause. Never run commands against systems without authorization.

## 10. Directory Outage Response Runbook

### Phase A — Detection and Triage (T0)

1. Receive alerts from synthetic bind/search, safe canary writes if present, IdP logins, Kerberos, replication, and JML backlogs.
2. Classify as **read unavailable**, **write unavailable**, **replication stale**, **site partition**, or **security compromise**.
3. Determine scope: single node, single site, single tenant/domain, all DCs, one service account, or a group of apps.
4. Identify critical flows: new logins, existing SSO/API sessions, Joiner, Mover, Leaver, service accounts, and admin access.
5. Assign incident commander, directory operator, and security owner; use communication channels independent of the failing directory.

### Phase B — Impact Mitigation

1. Curb retry storms at IdP/apps using timeouts and backoff; avoid exhausting connection pools.
2. Permit **already-authenticated and authorized** requests per pre-approved degraded policy; never simply "bypass LDAP login."
3. Durably persist all JML events; prioritize **Leavers and privileged role removals**.
4. If failing over, verify replicas, DNS/TLS/Kerberos, and **freshness of disabled/role states**.
5. If compromise is suspected, coordinate with security before restarts, restores, or rerouting that might destroy evidence.
6. When admin access is needed, use managed, audited break-glass paths.

### Phase C — Recovery

1. Restore failed infrastructure (network, DNS, TLS, storage, nodes, directory writer, KDC) per product runbook.
2. Verify both **search/read** and **create/modify** using lifecycle-managed test objects in an authorized environment.
3. Confirm replication converges and disabled users or updated group memberships are not reverted.
4. Test OIDC/SAML logins, Kerberos, LDAP bind, dependency-backed client credentials, APIs, and sensitive policies.
5. Drain the JML backlog via idempotent retries and event-ID reconciliation without overloading the newly recovered directory.

### Phase D — Data Assurance and Incident Closure

1. Read back actual state for all affected Leavers and Movers across designated replicas and target systems.
2. Confirm the IdP blocks new logins and residual tokens/sessions/credentials are handled within security limits.
3. Reconcile groups/attributes and SCIM for every Joiner/Mover; resolve duplicates and drift.
4. Review audit gaps, break-glass usage, used credentials, and temporary permissions.
5. Record actual RTO/RPO, MTTD/MTTR, root cause, replication lag, residual access duration, and preventive actions.

Declare full closure only when **user flows are restored and security/JML states are verified**.

## 11. Required Monitoring and SLOs

### 11.1 Do Not Rely on a Single "LDAP Up" Metric

| Flow | Suggested SLI | Why It Matters |
|---|---|---|
| Directory read | Percentage of valid searches/binds completing within latency threshold | Logins and attribute lookups depend on read results |
| Directory write | Percentage of user creates/modifies/disables confirmed within threshold | JML state can be stuck even while reads look fine |
| Replication | Age of oldest un-converged update on serving replicas | Reduces risk of reading stale roles/disabled flags |
| End-to-end OIDC/SAML | Percentage of real logins completing on time and within policy | Measures actual experience rather than process health |
| Kerberos/KDC | Success rate of new ticket issuance, categorized by error | Evaluates real domain authentication |
| Leaver | Time from effective time until each enforcement point confirms disable | Measures residual access |
| SCIM/Provisioning | Oldest event age, backlog, retries, and DLQ | Surfaces unpropagated identity changes |
| Security correctness | Number of access decisions using stale data beyond bounds, audit gaps | Prevents "high availability with wrong authorization" |

Separate legitimate rejections—such as wrong passwords, policy-locked users, or intentional policy denials—from system availability errors. Also report separately the rate of denials caused by **stale data or an unavailable control plane**.

### 11.2 Example Measurement Targets

The following figures are illustrative only for setting targets:

- Search SLO: ≥ 99.95% of valid transactions under 500 ms over 30 days.
- Write/disable SLO: ≥ 99.9% of valid requests confirmed within 60 seconds, where supported by the actual system.
- Directory replication: alert if security-critical groups/attributes fail to converge within a predefined deadline.
- Leaver residual access: each target system has its own revocation deadline and owner escalation.
- Site failover RTO: 30-minute target, with RPO bounded by identity-change classification.

Never claim **RPO = 0** solely because multiple DCs exist; base it on commit/replication mechanics and real site-loss tests.

### 11.3 Symptom-Based Alerting Before Total Outage

Track connection errors, pool exhaustion, p95/p99 search/bind latency, write errors, DNS discovery, TLS/cert expiration, clock drift, replication backlog, oldest JML event, `disabled` state mismatches across read points, and directory-related login failures. Trigger high-priority alerts for **overdue Leavers or unrevoked privileged permissions**, even if server dashboards appear green.

## 12. Game Day: Fault-Tolerance and Security Testing

Every test requires **controlled failure injection**, availability/security objectives, an owner, stop conditions, rollback, and evidence. Use test environments or authorized test accounts.

| Scenario | Expected Outcome | Evidence |
|---|---|---|
| Shut down one LDAP node/DC | Clients select a healthy endpoint; no TLS bypass | Connections, failover time, login/search success |
| Block DNS SRV or simulate IP change | Clients detect failure properly and recover when DNS restores | DNS traces, selected endpoints |
| Block IdP's bind account | Credential error classified separately from network error; alert fires | Bind result codes, IdP logs |
| Block writes only | Logins may continue; Joiner/Mover/Leaver queued, proper alerts | Write SLI, JML status, audit |
| Increase replication delay | Sensitive permissions not granted from stale memberships beyond bounds | Replica state, policy decisions |
| Disable user prior to failover | User is not reactivated by an older replica | State readback and login denial |
| Lose KDC while LDAP stays healthy | Correctly identify broken Kerberos flows and surviving cached sessions | Ticket tests, client traces |
| Directory outage during a Leaver event | Independent revocation paths proceed; failed targets escalate | Target confirmations, residual window |
| Restore old directory snapshot in sandbox | Reconcile revocations occurring after snapshot | Event journal, account state |
| Break-glass during SSO/domain failure | Emergency admin path works independently and logs | Session logs, alerts, cleanup |

### Sample Acceptance Criteria for a Replication Lag Scenario

1. Write a test user's disable event to the IAM store; record version and effective time.
2. Induce conditions where one replica has not yet received the update.
3. Send login or protected-resource requests routed to that lagging replica.
4. Verify policy-compliant behavior: deny/defer operations requiring latest state; never treat a stale response as proof the user still holds access.
5. Once replication recovers, verify all replicas and SaaS targets converge; record **effective revocation** time.

This test must output **permission correctness** results, not just HTTP 200 rates.

## 13. Common Anti-Patterns

**Hardcoding a single LDAP endpoint.** When that node fails, the entire application fails even with live replicas available. Use proper discovery/failover and test connection paths.

**Reading the nearest replica for every sensitive decision.** A lagging replica can return an active user or stale memberships. Enforce freshness limits, decision classification, and safe denials when needed.

**Equating healthy searches with a healthy directory.** Searches can succeed while writes/disables are blocked. Health and SLOs must measure functions separately.

**Temporarily letting all users bypass login on LDAP timeout.** This breaks authentication. Maintain sessions or caches strictly within previously verified token and policy limits.

**Extending group cache TTLs indefinitely.** Long caches cut load but prolong stale permissions after Movers/Leavers. TTLs must pair with revocation requirements and invalidation mechanisms.

**Treating backup restoration as the finish line.** Snapshots may miss HR events, role removals, or disablements after the backup timestamp. Replay/reconciliation and verification against re-granting access are mandatory.

**Simultaneous retries after an outage.** Thousands of clients reconnecting together cause a thundering herd, knocking the directory back down as it recovers. Use backoff, jitter, rate limiting, and controlled warm-up.

**Using a shared, overly broad bind account.** One expired or locked secret causes wide outages, while rescuing via shared admin accounts adds security risk. Use least privilege and isolate failure domains per app.

**Checking only whether the user is disabled in the directory.** JWTs, application sessions, Kerberos tickets, or SaaS credentials can remain alive. Verify at each enforcement point.

## 14. Practical Implementation Checklist

### Architecture

- [ ] Identify which directory is authoritative for accounts, groups, attributes, and lock states.
- [ ] Map dependencies from HR → IAM → directory → IdP/SSO → apps/SCIM and from directory to PDP.
- [ ] Deploy multiple replicas/zones, DNS/discovery, TLS, and KDC/Global Catalog per required topology.
- [ ] Know exact read, write, and replication paths; never confuse read-only replicas with writers.
- [ ] Maintain tested backups and a journal to replay post-snapshot JML changes.

### Security

- [ ] Bound JWT/session/cached-group TTLs with a revocation strategy.
- [ ] Handle privileged decisions safely when directory state is insufficiently fresh.
- [ ] Enforce target-level confirmation and deadline escalation for Leaver disablement.
- [ ] Enforce least privilege, secret rotation, and monitoring on bind/service accounts.
- [ ] Maintain an independent, drilled break-glass path decoupled from directory/SSO components prone to failing together.

### Operations

- [ ] Build dashboards measuring search, bind, write, replication, Kerberos, logins, provisioning, and residual access.
- [ ] Maintain synthetic checks and proper test accounts without logging secrets.
- [ ] Write runbooks isolating DNS/TLS/network/ACL/config issues from data or replication faults.
- [ ] Rehearse node/site failover, partitions, stale reads, restores, and backlog replay.
- [ ] Reconcile Leavers/Movers, sessions/tokens, groups/SCIM, and audits post-recovery before closing incidents.

## 15. Case Studies and Review Questions

### Case A — LDAP Search Works, Disable Fails

At 10:00, search health checks return normal results. At 10:03, HR sends an urgent Leaver event. The directory modify command fails due to a read-only backend; the IdP still holds an active SSO session and a SaaS app uses its own session.

**Task:** Determine how to detect the write outage, which revocations can execute independently, how to track per-target status, and criteria for closing the incident.

*Hint:* Split read/write SLIs, desired/committed/enforced states, durable queues, Leaver escalation, and residual access.

### Case B — Replication Lag After Failover

Directory replica A records that user U is disabled. Before the update reaches replica B, zone A goes down; the IdP fails queries over to B and sees U is still enabled.

**Task:** State the invariant to protect, how to evaluate data freshness, degraded-mode choices for sensitive operations, and the reconciliation procedure when zone A returns.

*Hint:* Version/watermark, fencing, enforcement targets, and preventing account resurrection.

### Case C — One Bind Account Breaks Multiple Applications

A shared service account used by five apps for LDAP lookups is locked after a password rotation updated only some of the apps. Multiple clients log `invalid credentials` and retry aggressively.

**Task:** Propose isolation steps, error checking without exposing secrets, safe configuration recovery, and preventive improvements.

*Hint:* Separate service identities, staged secret rotation, alerts, retry caps, and least privilege.

### Case D — Cached Logon and Network Access

An employee who previously logged into a Windows laptop can still sign in locally while the machine cannot reach a DC. That person just had accounting resource permissions revoked.

**Task:** Explain why successful local logon does not mean network resource access remains valid; identify the enforcement paths to inspect.

*Hint:* Cached interactive logon, Kerberos tickets, application sessions, resources requiring current authorization, and revocation.

## 16. Key Takeaways

A **directory outage** does more than slow down user lookups. It can block authentication, account modifications, new grants, and especially **timely permission revocation**. A directory still answering reads does not guarantee writes and replication are safe. Maintaining IAM resilience requires monitoring read/write/replication separately, designing freshness-aware failover, keeping durable JML events, prioritizing Leavers, verifying enforcement at every target application, and reconciling all state after recovery.
