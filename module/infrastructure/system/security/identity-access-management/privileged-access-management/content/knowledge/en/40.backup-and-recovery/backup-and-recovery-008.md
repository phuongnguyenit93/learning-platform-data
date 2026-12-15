# PAM disaster recovery

## 1. Objectives of PAM disaster recovery

Privileged Access Management (PAM) comprises controls for privileged accounts and operations: vaulting secrets, time-bound grants, brokering administrative sessions, rotating credentials, and capturing evidence. When PAM goes down, an organization can simultaneously lose the ability to administer systems and lose control over its strongest privileges.

**PAM disaster recovery (PAM DR)** is the capability to restore essential privileged services after an event exceeding local handling capacity, within agreed time and data-loss bounds, while preserving trust boundaries and traceability.

What gets recovered is not just PAM servers. A PAM service only truly functions when authorized users can reach the right resources with valid credentials through a controlled path producing corresponding evidence.

For example, an organization restores its vault database in 30 minutes yet still cannot open admin sessions because the IdP is down. Another logs into the PAM UI, yet passwords in the restored backup lag behind target host passwords. Neither has met service recovery objectives.

After this lesson, learners should be able to:

- Distinguish backup, high availability, failover, and disaster recovery in PAM.
- Map dependencies and define RTO/RPO and service tiers to recover first.
- Design emergency access paths that do not depend wholly on failing systems.
- Restore vaults, policies, credentials, sessions, and evidence in a controlled order.
- Test failover, post-intrusion recovery, and failback using observable criteria.

## 2. Backup, HA, and DR solve different problems

| Mechanism | Primary problem solved | Limitations to remember |
|---|---|---|
| Backup | Create data copies usable to restore to a point in time | Having copies does not prove decryptability, consistency, or credential usability |
| High availability (HA) | Maintain service when components fail within an architecture | Components may share one IdP, one region, or receive destroyed data together |
| Failover | Shift serving role to a standby system | Failing over to a compromised replica does not solve a security incident |
| Disaster recovery | Restore service after severe disruption or loss of trust domain | Requires people, processes, dependencies, data, access rights, and drills |
| Cyber recovery | Recover during suspected or confirmed intrusion | Must address intrusion source and evaluate trust before returning to service |

Replication lowers data lag between sites, yet can also copy deletions, misconfigurations, or altered data. A synchronous replica therefore does not substitute for independent recovery points with proper history and protection policies.

HA and DR may also share certain components, but real failure domains must be evaluated. Two servers at two sites do not create two independent recovery domains if both need the same key accessible only via a down IdP.

## 3. Identifying which services recover first

Not all PAM functions carry equal priority. Identify services by operational need and outage impact rather than server lists alone.

Illustrative recovery tiers:

| Tier | Needed services | Minimum dependencies | Reopening conditions |
|---|---|---|---|
| Emergency infrastructure admin | Access to network, virtualization, naming, or recovery systems | Recovery identities, admin network path, controlled credentials | Accountable owner, approval, and activity logging |
| Critical production admin access | Grant access for on-call ops on priority systems | Vault, policies, connectors, MFA, or approved emergency mechanism | Credentials reconciled and session evidence active |
| Application secret delivery | Serve secrets to designated workloads | Workload identity, delivery channel, valid secrets, and policies | Applications pass least-privilege connectivity checks |
| Full PAM operations | Broad rotation, reporting, lifecycle management, analytics | Supporting services and related integrations | Functional checks complete and backlog handled |

Top priority depends on the organization. Do not assume every account labeled "admin" must recover at the same instant.

For each service, specify:

1. Which resources and business functions depend on it.
2. Who may use it after recovery.
3. What minimal functionality is acceptable in degraded mode.
4. Which controls must remain enforced.
5. Maximum duration of degraded mode and who can end or extend it.

"Vault is running" is a technical milestone. "On-call staff can open admin sessions to payment systems strictly within approved scope and locate corresponding evidence" is a service outcome.

## 4. Designing RTO and RPO suited to PAM

### 4.1. RTO measures service recovery time

**Recovery Time Objective (RTO)** is the maximum outage duration set for a service. Organizations must standardize measurement start and end points; otherwise teams may report conflicting figures for the same incident.

In this lesson, measurement begins when disruption is confirmed and ends when priority services pass acceptance gates, not when VMs finish booting.

A PAM RTO must include time for:

- Detecting, assessing, and declaring DR.
- Activating on-call staff, securing approvals, and accessing recovery docs.
- Fencing old systems, preparing target environments, and restoring dependencies.
- Restoring data, keys, configurations, and session-handling components.
- Reconciling credentials, checking permissions, and verifying evidence.
- Reopening service within approved scope.

Tasks running in parallel should not be summed mechanically. Measure the critical dependency path determining when the service becomes genuinely usable.

### 4.2. RPO does not guarantee usable credentials

**Recovery Point Objective (RPO)** represents acceptable data loss, typically expressed as the interval between the recoverable data point and incident occurrence.

For PAM, RPO applies across multiple data types:

- Vault contents and rotation state.
- Policy configurations, privilege groups, and approval rules.
- Connector credentials and PAM service identities.
- Access logs and session recordings.
- Integration configs for apps, APIs, and secret delivery.

These groups may carry distinct RPOs. Do not infer "all session evidence loses at most 15 minutes" from "database RPO is 15 minutes".

Consider this scenario:

| Timestamp | Event |
|---|---|
| 09:00 | Consistent data point of vault backup |
| 09:04 | PAM changes password on target host and writes new value to live vault |
| 09:10 | Primary site suffers disaster |
| Post-restore | Vault restores to 09:00; target still holds password from 09:04 |

The data gap is 10 minutes, meeting a 15-minute vault RPO. Yet the restored password can no longer log in.

Conversely, if the target host is also restored, it may revert to yet another credential version. Both vault state and target resource state must be evaluated; never assume one side is always newer or always right.

### 4.3. Tracking privileged state drift

Beyond RTO/RPO, record operational indicators:

- Count of critical accounts with unverified credentials.
- Count of accounts with unknown rotation status.
- Count of applications with unsynchronized secrets post-recovery.
- Count of active emergency privileges.
- Duration and scope of evidence gaps.
- Count of old sessions or tokens not yet closed out.

These are supplemental indicators for operational decisions, not replacements for agreed RTO/RPO definitions.

## 5. Dependency map: where to recover from when PAM protects recovery systems?

PAM often depends on systems that PAM itself manages. This can create circular dependencies:

- Opening the vault needs keys in KMS.
- Entering KMS needs the IdP.
- Restoring the IdP needs accounts stored in the vault.

A DR plan must break this loop with a pre-designed, pre-tested bootstrap path.

### 5.1. Dependency groups to inventory

| Dependency group | Examples | Check question |
|---|---|---|
| Identity | IdP, directory, MFA, admin groups | If primary IdP is down, who authenticates recovery staff? |
| Cryptography | KMS, HSM, recovery keys, certs, backup decryption keys | Can recovery material be accessed if primary site or tenant is lost? |
| Infrastructure | Compute, storage, container or virtualization platforms | Are capacity and deployment rights available at the DR site? |
| Network | DNS, routing, firewalls, proxies, load balancers | Can DR PAM reach IdP, KMS, targets, and log stores? |
| Time and trust | Time sources, PKI, CA chains | Do tokens, TLS, and timestamps operate accurately? |
| Licenses and installers | Licenses, images, version configs, artifacts | Can needed versions launch without the primary system? |
| Evidence | Log stores, session storage, SIEM, ticketing | Can recovery activity be logged from the start? |
| People | Approvers, key custodians, operators, responders | Are alternates and out-of-band communication channels ready? |

### 5.2. Dependency-driven recovery sequence

A reference sequence:

```mermaid
flowchart TD
    A[Incident command and recovery identities] --> B[Isolated DR environment]
    B --> C[Admin network, time, and trust foundation]
    C --> D[Access keys and recovery backups]
    D --> E[Vault and PAM policies]
    E --> F[Connectors and session infrastructure]
    F --> G[Reconcile credentials and target resources]
    G --> H[Canary: permissions, sessions, and evidence]
    H --> I[Open services by group]
```

This is an illustrative model. In practice, steps may run in parallel and IdP/KMS positions may differ. An organization's map must specify real dependencies and corresponding emergency access paths.

Bootstrap documentation must remain accessible when PAM, internal wikis, and primary SSO are all down. Offline copies must be protected, versioned, and updated by procedure; never embed secrets directly into runbooks.

## 6. Designing recovery components

### 6.1. Control plane

The control plane holds the vault, policies, account catalog, approval workflows, and management state.

Recovery backups must include the exact data required by the PAM product for a consistent state. Depending on the solution, copying open database files may not yield a valid backup. Backup and restore methods must rely on product-supported mechanisms.

Record software versions, data schemas, encryption configurations, and upgrade sequences. Do not assume an old backup loads directly into any newer version.

### 6.2. Access and execution plane

Connectors, session brokers, jump hosts, rotation services, and secret delivery determine what PAM can do on targets.

Post-restore, these components may still hold stale credentials, certificates, or machine identities. A connector starting cleanly does not prove authorization to manage the right accounts.

Prepare the capability to redeploy from clean sources using controlled configs and appropriate identities. In intrusion scenarios, never reuse session brokers or images suspected of compromise simply because doing so is faster.

### 6.3. Evidence plane

Logs, session recordings, and linking metadata must recover both content and searchability.

For example, if session video files survive while the database mapping videos to users, target accounts, and approval requests is lost, investigative value drops sharply.

Distinguish:

- Reading historical recordings.
- Continuing to record new sessions.
- Proving links among actions, identities, and resources.
- Detecting evidence gaps or tampering.

If centralized logging is unavailable, local logging mechanisms must be protected, sized, time-synced, and equipped with forwarding procedures afterward. Test whether the actual product supports this mode.

### 6.4. Storage and administrative domains for recovery copies

Recovery copies must withstand threats in the chosen threat model. Measures may include off-site copies, offline copies, or storage with appropriate tamper/deletion protections.

Independence is more than a different bucket or storage account. Examine:

- Are admin accounts shared with production PAM?
- Can a compromised account delete both backups and decryption keys?
- Can production admins alter retention policies?
- Is recovery possible if the primary tenant, network, or billing account fails?
- Can responders actually retrieve copies and use keys?

Immutable storage protects within its capabilities, but does not ensure clean input data, usable keys, or consistent backups.

## 7. Classifying incidents before deciding to recover

Not every incident warrants immediate failover to a standby site.

| Scenario | What to verify | Potentially appropriate direction |
|---|---|---|
| Single node failure; trust intact | Are cluster and HA mechanisms operating properly? | Handle via HA per design; full DR declaration unneeded |
| Primary site loss; no intrusion signs | Are standby site, connectivity, and replication ready? | Controlled failover and credential reconciliation |
| Corrupted or accidentally deleted data | When corruption started; whether replicas were affected | Restore to an appropriate data point |
| Suspected vault or admin compromise | Blast radius, trusted recovery point, exposed keys/secrets | Cyber recovery in a clean env with incident response |
| IdP or KMS unavailable | Which failed first; does bootstrap path work? | Recover dependency or invoke approved emergency mechanisms |
| Log or session store down | Does policy allow degraded operations? | Restrict access or use tested alternate evidence mechanisms |

In security incidents, the newest copy may not be the most trustworthy. Selecting the recovery point must rest on incident assessment and available evidence.

An older data point may exceed desired RPO yet remain necessary. Document actual data loss, impact, and risk acceptance explicitly; never tweak measurements to report RPO as met.

## 8. Command authority and emergency access paths

### 8.1. Role separation to prevent unilateral execution

A reference role model:

| Role | Responsibilities |
|---|---|
| Incident commander | Declare DR, coordinate, set priorities, and communicate |
| Security approver | Assess trust domain, degraded scope, and privilege-opening conditions |
| PAM recovery team | Restore, execute technical checks, reconcile, and report |
| Recovery material custodian | Grant access to keys or bootstrap material per workflow |
| Target system owner | Confirm credentials, functionality, and application impact |
| Evidence manager | Collect timeline, logs, tickets, and test results |

One person may wear multiple hats in small organizations, provided gaps in separation of duties are documented with compensating controls. Never allow a single individual to fetch recovery keys, open all privileges, and self-certify outcomes without independent audit trails.

### 8.2. Break-glass must survive the planned incident

Emergency access must be designed for the exact systems needing recovery. An emergency account stored solely inside the unavailable vault will not solve opening the vault.

Attributes to define:

- Individual identities or accountability mechanisms when shared accounts are unavoidable.
- Minimal privilege scope sufficient to bootstrap.
- Storage and opening procedures for recovery material, such as multi-person workflows.
- Authentication capability when the primary IdP is down.
- Usage time limits and monitoring.
- Post-use revocation, rotation, and reconciliation.

Never assume fast recovery permits disabling MFA, sharing passwords over chat, or opening the entire management network. If any control cannot be maintained, prepare an explicit degraded mode with an owner, time limit, and compensating evidence.

### 8.3. Maintaining auditing during bootstrap

Early stages may occur before PAM session recording resumes. Prepare appropriate capture mechanisms:

- Activity logs by operator, timestamp, and resource.
- Approvals tied to incident IDs.
- Records of emergency privilege grants and revocations.
- System-level evidence from infrastructure and targets.
- Protected temporary storage and transfer paths to the primary store.

Never put passwords, private keys, recovery codes, or tokens into tickets, command logs, or evidence screenshots.

## 9. Gated PAM DR runbook

Runbooks should separate actions, evidence, and gate conditions. A checklist reading merely "restore database, restart service" is unusable under incident pressure.

### Phase 0 — Declaration and scoping

Confirm which services are down, start the timer, and open an incident ID. Classify whether the event is primarily availability, data, or security.

Record:

- Priority services to recover.
- RTO/RPO and measurement end criteria.
- Target site or environment.
- Commander, approvers, and execution teams.
- Unknowns that could affect trustworthiness.

**Transition gate:** clear activation decision, scope, and accountability.

### Phase 1 — Isolation and preventing split control

Before letting the DR system rotate or grant privileges, neutralize the primary system to avoid two controllers managing the same target accounts.

Fencing may involve networking, cluster roles, write privileges, rotation services, job queues, or product-specific mechanisms.

Do not check only "primary site unreachable". A site disconnected from operators may still reach targets and keep changing passwords.

In security incidents, coordinate with incident response to preserve evidence and block attackers from reaching the DR environment.

**Transition gate:** proof that a single control domain can modify privileged state, or all automated tasks halted until established.

### Phase 2 — Preparing foundation and trust

Verify compute, storage, time sources, DNS, routing, firewalls, PKI, and key access paths.

Use installers, images, and configs from controlled sources. Open only required recovery network flows, logging every change.

If primary IdP or KMS is unavailable, activate designed bootstrap paths. Never change encryption methods or skip checks merely to force a backup to load.

**Transition gate:** target environment fit to run PAM and recovery team holds required material per procedure.

### Phase 3 — Selecting and verifying the recovery set

Identify the data point, version, and co-dependent components. Verify accessibility, integrity per designed mechanisms, and decryptability.

A recovery set may include databases, required keys, configs, session metadata, certificates, and version info. Actual lists must match the product; never stitch data from differing timestamps ad-hoc.

In intrusion scenarios, hash checks only prove data matches a trusted reference value. They do not prove the data lacks malicious configuration.

**Transition gate:** approved recovery point and compatible, decryptable dataset with no unresolved conflicts.

### Phase 4 — Restoring PAM in restricted state

Restore components in supported sequence. Keep tasks capable of mutating targets inactive until reconciliation and fencing pass.

Tasks to control include:

- Automated rotation and reconciliation.
- Credential or secret issuance to applications.
- Provisioning, revocation, and directory-sync jobs.
- Pre-incident queued tasks.
- Connectors authorized to change passwords or account settings.

Queued access requests may have expired or completed before the outage. Never blindly replay queues just because queue restore succeeded.

**Transition gate:** vault and configs operate in restricted mode; no uncontrolled automated changes occur.

### Phase 5 — Reconciling credentials, identities, and policies

Reconcile priority account groups and services first. Determine which credentials work, which accounts are locked, which rights are excessive, and what needs reconciliation.

Inspect:

- Group memberships and permissions restored from older copies.
- Accounts disabled or personnel departed after the recovery point.
- Expired approvals.
- Connector and workload secrets.
- Certificates or tokens potentially issued or revoked after the recovery point.

If primary identity sources remain down, open only verified identities; never assume user lists in backups are still valid.

**Transition gate:** each service group has a clear status list and unverified items are isolated.

### Phase 6 — Canary testing and restricted service opening

Use a representative set of accounts and resources with bounded impact to test the full path:

1. Authorized users authenticate and receive exact rights.
2. Unauthorized users are denied.
3. Sessions open to exact resources with exact accounts.
4. Limits like grant duration or command scope enforce as designed.
5. Credentials work; test rotation results reconcile cleanly.
6. New evidence is generated and retrievable.
7. Test rights or sessions close and revoke as required.

A single successful login does not replace denial testing. A successful rotation also does not prove secret-consuming apps received the new version.

**Transition gate:** service group passes defined tests and authorized owners accept reopening scope.

### Phase 7 — Expansion, monitoring, and backlog handling

Expand by resource group. Monitor login errors, lockouts, rotations, connector load, secret-delivery latency, and evidence capture.

Document which services remain degraded and when they will be addressed. If faults appear, hold or narrow scope; restoring full snapshots is not always required to revert an operational step.

**Service recovery closure gate:** agreed service criteria met while post-incident backlog and owners remain tracked.

## 10. Post-restore credential reconciliation

This is one of the easiest areas to break services if treated as routine synchronization.

### 10.1. Triage before attempting logins

| Status | Meaning | Expected action |
|---|---|---|
| Confirmed match | Credential tested valid against target | Permit use within opened scope |
| Unknown | Insufficient version evidence or untested | Hold isolated or perform bounded checks |
| Confirmed mismatch | Vault credential disagrees with target state | Use supported reconciliation or reset workflow |
| Suspected compromised | Credential may have been accessed improperly | Treat as exposed; coordinate IR and replace |
| Unmanageable | Missing recovery rights or target down | Assign system owner, keep restricted, track separately |

Do not sequentially try multiple old passwords across large fleets. That triggers lockouts, generates noise, and widens disruption.

### 10.2. Reconciliation requires an independent authority

If using a reconciliation or recovery account to reset passwords, verify that account itself remains valid, properly scoped, and free of state drift.

Reference sequence per account:

1. Verify owner, target resource, and incident status.
2. Confirm only one PAM system manages the account.
3. Verify or restore credential via supported mechanisms with proper retry limits.
4. Set a new credential if needed and confirm the vault records success accurately.
5. Verify usage on the target and dependent consumers.
6. Log outcome via metadata without recording secret values.
7. Re-enable periodic rotation only after prerequisites finish.

Never push old backup passwords down to targets just to "make both sides match", especially when old passwords may be compromised or revoked.

### 10.3. Service accounts require checking secret consumers

Changing a service account password can impact multiple applications and scheduled jobs. Reconciliation must identify who uses the secret, who receives new versions, and whether transition windows exist.

Depending on the system, options include replacing credentials, supporting parallel credentials during a controlled window, or changing service identities. Never assume every target supports two simultaneous credentials.

If overlap is used, define expiration, permissions for both versions, and old-version revocation conditions. The goal is restoring apps without leaving old secrets lingering indefinitely.

### 10.4. Passwords are not the only state type

API tokens, SSH keys, certificates, dynamic secret leases, and open sessions have different validity mechanics.

- Restoring a "revoked" record does not ensure the issuer or verifier revoked the token.
- Deleting a key from the vault does not delete the corresponding public key from targets.
- Changing a password does not necessarily terminate authenticated active sessions.
- Restoring a lease database does not prove dynamic secrets remain valid at the issuing backend.
- Restoring a certificate does not prove private keys and trust chains remain valid.

Enforce state at the real validation point: targets, issuers, session proxies, or application systems.

## 11. Example recovery of a critical admin service

A hypothetical enterprise sets these targets for critical production admin access:

- RTO: 180 minutes.
- Vault data RPO: 15 minutes.
- Reopen only with MFA or approved emergency path, exact rights, and access evidence.
- All PAM accounts and reports are not required to be fully operational within 180 minutes.

These figures are purely illustrative; they are not PAM defaults.

Drill timeline recorded:

| Elapsed time from outage | Key activities | Outcome |
|---|---|---|
| Minutes 0–15 | Detect, triage, declare DR | Scope and owners locked |
| Minutes 15–30 | Fence primary system, confirm target env | No dual rotation controllers remain |
| Minutes 30–60 | Restore trust paths and key access | Recovery team accesses required material |
| Minutes 60–100 | Restore vault and configs in restricted state | Internal PAM services active |
| Minutes 100–135 | Reconcile priority account group | Canary group credentials and rights confirmed |
| Minutes 135–155 | Canary tests, evidence checks, and approval | Priority service group opens |
| After minute 155 | Expand remaining groups | Tracked as remaining recovery work |

Recovery time for the priority service group is 155 minutes under the set definition, meeting the 180-minute RTO. This does not mean all of PAM is fully recovered.

If the restored data point was 10 minutes before the outage, the 15-minute vault RPO is also met. However, accounts rotated during those 10 minutes still need reconciliation. Reports must separately document RPO results and reconciled drifted accounts.

Suppose at 155 minutes a priority application still lacks its new secret. If that app is inside the service scope required to complete RTO, measurement has not ended. Never drop an application from scope post-incident just to make results look better.

## 12. Recovering after PAM compromise

When attackers are suspected of accessing the vault or PAM admin plane, coordinate DR with incident response. Restoring rebuilds the system; it does not automatically remove access attackers already gained.

Issues to resolve include:

- Which recovery point is trustworthy and on what basis.
- Which admin identities, API tokens, connectors, keys, and certificates may be exposed.
- Whether unauthorized policies, groups, jobs, or configs exist.
- Which targets may have been modified outside PAM.
- In what order to replace credentials without causing widespread disruption.
- Where old sessions, tokens, and keys must be revoked.

Do not assume every secret is leaked without evidence, yet never treat "no secret-read logs seen" as proof of safety when log integrity itself is suspect.

Within the assessed blast radius, prioritize high-impact credentials or those granting access to recovery infrastructure. Coordinate replacement plans with app owners because uncoordinated mass rotation can cause additional outages.

A rebuilt PAM can be re-compromised if compromised admin identities are reused or connections open to untreated target infrastructure. Service opening conditions must therefore cover trustworthiness of dependencies along the access path.

## 13. Failback: returning to the primary system under control

Once the primary site returns, its local data is usually no longer authoritative. It may lack rotations, policy edits, audits, and transactions performed during DR.

Failback requires its own plan:

1. Identify which system holds authoritative state and the duration DR served.
2. Rebuild or restore the primary site from trusted state.
3. Synchronize data using product-supported mechanisms.
4. Reconcile policy, privilege, credential, and evidence changes created in DR.
5. Select a cutover window and handling for active jobs, sessions, and tokens.
6. Fence the serving side before the new side gains rights to modify targets.
7. Canary-test and verify a single control domain.
8. Revoke emergency privileges, rotate used materials, and finalize reports.

Do not power on the old site as-is and let both sites "auto-sync". Never manually merge two vault databases unless the product supports that workflow.

If failback fails, deciding to return to DR must account for changes made after cutover. "Roll back to snapshot" does not undo passwords, keys, tokens, or actions executed on targets.

## 14. DR drills must produce usable evidence

### 14.1. Graduated drill levels

| Drill level | What gets tested | What remains unproven |
|---|---|---|
| Tabletop | Roles, decisions, dependencies, docs, and communications | Actual restore duration or credential usability |
| Isolated restore | Backups, decryption, compatibility, and startup | Live production access paths |
| Representative service test | Identities, connectors, credentials, policies, apps, and evidence | Full load and all production dependencies |
| Planned failover | Role shift, fencing, DR operations, and failback | Full conditions of unexpected disaster or intrusion |
| Cyber recovery scenario | Trusted recovery point, clean sources, secret handling, reopening criteria | Does not substitute for real incident investigation with specific evidence |

Safeguards must prevent drill environments from auto-changing production passwords, pushing secrets to live consumers, or replaying old jobs.

A restore environment holding production credential copies still contains sensitive data. Network isolation, least privilege, log protection, and post-drill data disposal must be planned.

### 14.2. Concrete PASS/FAIL criteria

A reference criteria set:

- Recovery set opens via the defined key-management process.
- Recovery team authenticates while primary dependencies are simulated down.
- Fencing is proven active before enabling target-modifying jobs.
- Authorized accounts access exact resources; unauthorized accounts are denied.
- One credential-drift case is handled properly.
- One representative application receives valid secrets post-cutover.
- New session recordings are searchable alongside identity, resource, and approval.
- Evidence gaps are quantified and handled per policy.
- RTO/RPO met per agreed scope and milestones.
- Emergency privileges are revoked and failback or drill teardown completes safely.

Do not write just "restore succeeded". Record timestamps, observed outcomes, representative resources, and verifiers.

### 14.3. When is re-drilling required?

Drill frequency depends on business needs, risk levels, and organizational policy. Beyond regular schedules, consider re-drilling after changes affecting recoverability, such as:

- PAM version or vault architecture changes.
- IdP, MFA, KMS/HSM, PKI, or key-management changes.
- DR site, DNS, routing, or management path changes.
- Rotation mechanism, connector identity, or secret-delivery changes.
- Backup policy, retention, or recovery-store admin privilege changes.
- Turnover among key custodians and authorized approvers.

A PASS result predating major changes is insufficient to prove the new architecture still meets objectives.

## 15. Records and metrics to retain post-recovery

Recovery records should link to the incident or drill ID, covering:

| Evidence group | Required content |
|---|---|
| Decisions | Activation rationale, scope, approvers, accepted degradation |
| Timeline | Outage start, DR declaration, each technical gate, service open, and failback |
| Recovery set | Backup IDs, data points, versions, check and decryption outcomes |
| Fencing | Disabled components, verification method, control-transfer timestamp |
| Credentials | Reconciled accounts, outcomes, timestamps, verifiers; no secrets |
| Access rights | Who received emergency rights, scope, duration, and revocation evidence |
| Session evidence | Storage location, searchability, identity links, and discovered gaps |
| Outcomes | Actual RTO/RPO, unmet criteria, backlog items, and owners |

Useful metrics include time to first controlled admin session, percentage of priority accounts reconciled, time to revoke emergency rights, and repeat defects from prior drills.

Never substitute count of booted servers for service outcomes. Also never merge distinct data types into a single RPO if they have different recovery mechanisms and lag.

## 16. Common mistakes

| Mistake | Consequence | Design fix |
|---|---|---|
| Backing up only vault database | Missing keys, configs, or dependencies to restore | Define and test complete product recovery sets |
| Recovery keys reachable only via primary PAM/IdP | Cannot bootstrap when those systems fail | Design controlled independent recovery paths |
| Enabling rotation immediately post-restore | Causes conflicts, lockouts, or app outages | Fence, isolate jobs, and reconcile before reopening |
| Treating replicas as clean copies | Restores destructive ops or tampered configs | Maintain recovery history and evaluate data points |
| Letting two sites manage accounts concurrently | Passwords ping-pong; state becomes indeterminate | Single control domain authorized to mutate at a time |
| Testing only allowed logins | Misses excess rights or broken policies | Add denial tests and privilege expiration checks |
| Opening unbounded emergency rights | Leaves persistent backdoor post-incident | Enforce scope, duration, and revocation evidence |
| Restoring systems while skipping logs/sessions | Loses privileged-activity traceability | Put logging and searchability into service-open gates |
| Failing back by booting old site | Loses new state and recreates split-brain | Plan authoritative transition, sync, and fencing |
| Reporting RTO met as soon as UI loads | Masks broken credentials or apps | Measure until agreed service criteria pass |

## 17. Case study exercise

An enterprise has its primary vault at site A and standby at B. Site A loses connectivity. B can start the vault, yet it is unknown whether A is still changing passwords on targets. The latest backup predates a rotation wave; primary IdP and session storage are also unreachable.

Design a plan answering:

1. Which conditions must be verified before B may change passwords?
2. How does the recovery team authenticate and obtain decryption material?
3. Which accounts are reconciled first, based on what service priority?
4. If old credentials mismatch, who holds authority to reconcile and handle secret consumers?
5. While centralized session recording is down, which approved operating mode applies and what evidence is required?
6. Which tests prove unauthorized users remain blocked?
7. When A returns, which state is authoritative and how is failback executed?

A well-founded solution recognizes that B starting up is insufficient to expand privileges. Fencing, bootstrap, reconciliation, permission checks, and evidence are needed at every gate. If any mandatory condition is missing, hold the corresponding service group in restricted state and resolve the gap rather than opening all of PAM and checking later.

## 18. Core principles to remember

PAM DR recovers a privileged control service encompassing data, identities, keys, connectivity, target account states, and evidence.

RTO must measure to usable service within agreed scope. Meeting RPO does not mean post-restore credentials match targets.

Before enabling state-changing tasks, confirm a single valid control domain. Post-restore, reconcile credentials and permissions by priority; before expanding, test both allowed and denied paths.

Executable plans must be drilled with real dependencies removed, including failback, emergency-privilege revocation, and reconcilable evidence.
