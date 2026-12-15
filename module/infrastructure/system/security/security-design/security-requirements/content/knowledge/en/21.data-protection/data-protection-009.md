# Backup protection

## 1. Backups are also assets requiring protection

Backup protection is the set of requirements safeguarding backup copies, backup creation and management systems, encryption keys, recovery catalogs, and restore procedures. The goal is keeping data usable when needed while preventing backups from becoming a path for leaking or destroying information.

A backup typically contains data from many users, tenants, or operational periods. Someone able to read it can bypass application-level authorization controls. Therefore, backups require protection matching the source data and the aggregated scope of the copy.

In the **Data protection** chapter, “the system must have backups” is insufficient for design or testing. Security goals must become concrete requirements:

- Who may create, read, restore, modify policies for, and delete backups?
- When production or admin accounts are compromised, which copies remain outside that destruction scope?
- Do keys, backup catalogs, and recovery dependencies stay usable when primary systems go down?
- To what point in time can data be recovered, within how long, and with what reliability?
- What evidence shows restored data is accurate, complete, and safe to resume serving?

This lesson uses a multi-tenant order management service as an example. Durations, thresholds, and test schedules below are illustrative choices and must be adjusted to actual business impact and threat models.

## 2. Defining scope and concepts accurately

### 2.1. A backup is more than a single data file

Scope to specify includes both data and components needed to make that data usable:

| Component | Impact if missing or compromised |
|---|---|
| Databases, transaction logs, files, and business objects | Lost records, broken relationships, or missed recovery points |
| Catalogs, manifests, indexes, and version metadata | Cannot locate right copy or assemble recovery chain |
| Keys and decryption requirements | Files exist yet data is unreadable, or unauthorized parties can decrypt |
| Backup policies, permissions, schedules, and retention configs | Jobs fail to run, data stays past limit, or copies expire prematurely |
| Configs, schemas, releases, and recovery runbooks | Data incompatible with application or service cannot be rebuilt |
| Identity infrastructure, DNS, network, and recovery tooling | Cannot sign in or reach backup stores during an incident |
| Temp files, test restores, and reports | Creates uncontrolled extra sensitive copies |

Never copy all secrets into one shared store by default. For each secret type, define how it is safeguarded, reissued, or rotated upon recovery. Old keys may be needed to decrypt backups, whereas compromised access credentials must be rotated before reopening service.

### 2.2. Distinguish backups from easily confused mechanisms

| Mechanism | Purpose | Why insufficient as backup protection |
|---|---|---|
| Replication | Maintain near-real-time replicas for availability | Can propagate deletions, corrupted data, or malicious encryption |
| Snapshot | Capture state at a point in time | If in the same admin domain or deleted with source, lacks needed independence |
| Directory sync | Keep contents matching across locations | Accidental deletion or edits propagate to destinations |
| Archive | Retain data long-term for a defined purpose | Retrieval latency and completeness may not meet service recovery needs |
| Backup | Preserve recovery points per policy | Valuable only when copies, dependencies, and restore procedures are verified |

Snapshots or replication can be components of a backup solution. What matters are proven properties: recovery points, version history, isolation, retention, governance permissions, and post-incident usability.

### 2.3. Four properties to specify

- **Confidentiality:** unauthorized parties cannot read data even if obtaining backup media or objects.
- **Integrity and provenance:** detect tampering, missing pieces, or copies not from an accepted source.
- **Availability for recovery:** retrieve data, keys, tooling, and compute capacity within required time.
- **Accountability:** trace key actions and changes without logging unnecessary sensitive data.

Encryption does not stop authorized users from deleting copies. Immutability does not stop authorized readers from extracting data. Successful job reports do not prove the application runs properly after restore. Each property requires separate requirements and evidence.

## 3. Starting from risks and blast radius

### 3.1. Threat model for the order service

| Risk ID | Scenario | Consequence | Requirement direction |
|---|---|---|---|
| R-BKP-01 | Compromised application account attempts to delete backups | Loses both source and recovery path | Separate backup identity; app has no store admin permissions |
| R-BKP-02 | Compromised production admin account | Snapshots and copies under same admin rights destroyed | Recovery copies sit in independent admin domain or suitable offline state |
| R-BKP-03 | Backup store or download files read without authorization | Concentrated multi-tenant data breach | Encryption, key management, and limits on read, download, restore |
| R-BKP-04 | Missing, corrupted backup or broken log chain | Cannot recover to required point | Chain checks, manifests, consistency checks, and restore drills |
| R-BKP-05 | Keys or identity service lost alongside primary system | Copies exist yet remain unusable | Tested dependency recovery paths and emergency access |
| R-BKP-06 | Attacker persisted long before backup creation | Restores compromised state | Retain multiple generations; select clean recovery point and verify before reopen |
| R-BKP-07 | Restore brings back old permissions, secrets, or deleted data | Reintroduces vulnerabilities or data exposure | Reapply current security state and reconcile post-restore |
| R-BKP-08 | Test restore files left in broadly accessible environment | Unexpected sensitive data store created | Isolate test environments, set expirations, and verify cleanup |

“Blast radius” is the set of assets affected together by one incident or compromised privilege. Two differently named buckets under the same account with full delete permissions do not establish independence against that account.

### 3.2. View the entire recovery path

```mermaid
flowchart LR
    P[(Production data)] --> J[Backup job with dedicated identity]
    J --> B[(Controlled backup store)]
    B --> I[(Isolated recovery copy)]
    J --> C[Catalog and manifest]
    K[Key management system] --> J
    B --> R[Isolated recovery zone]
    I --> R
    C --> R
    K --> R
    R --> V[Data and security verification]
    V --> S[Controlled service reopening]
```

The diagram does not claim all copies must use the same technology. For each arrow, identify identities, permissions, transport protection, failure modes, and operational evidence.

If the backup store is independent yet keys exist only inside an unreachable production system after disaster, the recovery path still breaks. Independently evaluate data, control plane, and decryption dependencies.

## 4. Specifying measurable recovery objectives

### 4.1. RPO, RTO, and retention answer three distinct questions

**Recovery Point Objective (RPO)** is the target for acceptable data loss, expressed in time. When measuring, identify the actual data point consistently recoverable—not merely when the latest backup job started.

**Recovery Time Objective (RTO)** is the target time to restore defined service capabilities after disruption. Clearly specify start time, end time, and which functions must operate to count as recovered.

**Retention** is the duration or conditions for keeping copies. Keeping backups for 30 days does not mean losing at most 30 minutes of data or recovering within 30 minutes.

NIST SP 800-34 provides a contingency planning framework linking impact analysis to strategies, testing, and capability maintenance. Use it to structure turning business needs into concrete objectives and plans. [NIST SP 800-34 Rev. 1](https://csrc.nist.gov/pubs/sp/800/34/r1/upd1/final)

### 4.2. Example measurement definition

For an infrastructure outage at 10:00, suppose the latest consistently restored data point is 09:50 and the service meets operational criteria at 13:10:

```text
Disruption timestamp t0              = 10:00
Recoverable data point tr            = 09:50
Time service meets criteria t1       = 13:10

Data loss in time = t0 - tr = 10 minutes
Actual recovery time = t1 - t0 = 3 hours 10 minutes
```

If the scenario target is RPO at most 15 minutes and RTO at most 4 hours, this drill passes both timing targets provided data and security checks also pass.

In the example, RTO runs from service disruption, so detection and mobilization time fall inside the measurement. Never push the start anchor forward to when someone clicks “restore” just to make metrics look better.

A 09:50 point counts only if all components are present, decryptable, and recoverable. If the latest consistent point is actually 09:35, data loss is 25 minutes even if the backup UI reports several nearby jobs succeeded.

### 4.3. Separate targets by scenario and data type

| Example scope | Illustrative RPO | Illustrative RTO | What must be verified |
|---|---|---|---|
| Orders on single-region loss | At most 15 minutes | At most 4 hours | Required data and logs remain accessible outside failed region |
| Order attachments | At most 1 hour | At most 8 hours | No unrecoverable dangling file references created undetected |
| Single table lost due to operator error | Per approved restore point | Per defined recovery scope | Never overwrite valid newer transactions outside scope |
| Prolonged intrusion incident | Determined by trusted point and business impact | Determined by incident response plan | Assess attacker dwell time and retained backup generations |

Do not assume a 15-minute infrastructure-outage target still applies when rolling back to an older clean point after intrusion. If no trusted point exists within the target window, report non-attainment and manage risk with business owners.

Defining “service recovered” should include essential flows such as reading orders, creating new orders, tenant permission checks, accessing required files, and audit logging. A database merely booting is only an intermediate step.

## 5. Protecting confidentiality and access permissions

### 5.1. Encrypt both in transit and at rest

Requirements must cover transit to the store, copies inside the store, exports to other media, and temporary data during processing. Never just write “backup encrypted” while ignoring download paths or restore directories.

For each encryption layer, specify approved algorithms and configs, key storage location, identities allowed to decrypt, and proof config is active. Never invent custom cryptography for backup formats.

At-rest encryption in a store may still return decrypted data to any identity with valid read permissions. Therefore, test reads with unauthorized identities rather than merely checking an encryption toggle in an admin console.

### 5.2. Manage keys across copy lifecycles

- Separate store administration from key management or usage per assessed risk.
- Tag copies with key references and versions needed for decryption; never write keys into manifests or logs.
- Retain ability to use historical key versions while backups depending on them remain recoverable.
- Maintain procedures to re-grant access or recover keys when primary region, account, or system is unavailable.
- Assess impact before disabling or destroying keys; key loss can permanently destroy recoverability.
- Test recovery paths with primary dependencies unavailable rather than only testing decryption during normal operations.

Key rotation generating a new key does not prove old backups were re-encrypted. Know whether tooling re-encrypts data, rewraps data keys, or keeps relying on old keys, and record matching evidence.

### 5.3. Action-based authorization

| Example role | Granted permissions | Constraints to state explicitly |
|---|---|---|
| Backup creation job | Read required source scope, write copies, update status | Cannot delete protected copies; cannot alter retention or grant itself permissions |
| Operations monitor | View job health, capacity, lag, filtered errors | Cannot download data or decrypt backups |
| Recovery operator | Restore approved scope into controlled target | Cannot restore real data into arbitrary environments |
| Policy administrator | Change schedules and policies through controlled process | Changes shortening protection require separate approval level |
| Key administrator | Manage keys per assigned duties | Does not automatically read or export backup data |
| Auditor | Read required evidence and events | Does not need business payloads |

Production application accounts must not administer backup stores. Privileged operations may require strong authentication, time-bound elevation, and separate approval per risk level. Emergency access paths also require scoping, auditing, and drills; never let them become an uncontrolled shared password.

## 6. Guarding against deletion, ransomware, and correlated loss

### 6.1. Separate protection properties

- **Offline:** copies have no online access path in their defined resting state. When connected to write or restore, constrain the exposure window.
- **Administrative isolation:** compromised production privileges cannot directly control independent copies.
- **Immutability or WORM:** prevents modification or deletion during the protection window under the exact semantics of the chosen mechanism.
- **Location separation:** lowers correlated site or region loss risk, yet does not automatically create permission isolation.

CISA recommends maintaining offline, encrypted backups and regularly testing availability and integrity in recovery scenarios. That underpins requirements for independent copies and restore tests rather than checking job schedules alone. [CISA: #StopRansomware Guide](https://www.cisa.gov/sites/default/files/2025-03/StopRansomware-Guide%20508.pdf)

An online copy with immutability is not automatically offline. A copy in another region under the same global deletion privilege also fails to defend against compromise of that privilege.

### 6.2. Write immutability requirements against real capabilities

Example: “During the 30-day protection window of the tamper-resistant copy tier, application identities, production admins, and backup jobs must not modify, delete, or shorten retention on written copies.”

To verify this statement, establish:

1. Which identities and permissions are in test scope?
2. Does lock mode let any special privilege bypass it?
3. What happens if someone disables backup schedules, stops replication, alters lifecycle rules, or closes accounts?
4. Are catalogs, transaction logs, object versions, and required keys protected equivalently?
5. When capacity or budget fills up, does the mechanism silently purge protected copies?

Do not assume every product labeled “immutable” blocks the same privilege set. Document limits, test exact lock modes, and handle residual risk.

### 6.3. Having old copies does not guarantee a clean copy

If data was corrupted or systems compromised before backup time, copies preserve the issue. Maintain multiple recovery points, history matching realistic incident-detection windows, and procedures to choose a trustworthy point.

A clean malware scan does not absolutely prove a copy is clean. Reopening service requires combining investigation, copy provenance, data verification, rebuilding into trusted environments, and assessing residual risk.

## 7. Ensuring integrity and consistency

### 7.1. Multi-layer verification

| Verification layer | Questions to answer |
|---|---|
| Transit and storage | Are parts missing, blocks corrupted, or objects unreadable? |
| Manifest and recovery chain | Are full backups, incrementals, and logs complete in required order? |
| Provenance | Did the copy originate from accepted source, time, and version? |
| Application consistency | Do databases, files, and events form a valid business state? |
| Post-restore security | Are permissions, tenants, secrets, patches, and security configs right? |

Checksums detect changes relative to a reference value. If an adversary can modify both the backup and an adjacent checksum, comparison cannot prove provenance. Under corresponding threat models, use cryptographic integrity metadata or signed manifests with an independently governed, verifiable root of trust.

Authenticated encryption, signatures, or tool integrity checks matter only when verification actually runs and verification failure blocks data use. Never ignore integrity warnings to keep automated recovery moving.

### 7.2. Service-level consistency state

Snapshots can capture storage state without guaranteeing in-flight transactions or cross-service dependencies are consistent. Specify supported mechanisms: application coordination, transaction log capture, replay, or reconciliation workflows.

For example, an order record committed while its contract file missed the object storage backup. Restoring the database alone is insufficient. Criteria must detect missing references and define recovery or business remediation.

With incremental chains, losing one piece can invalidate subsequent points. Retention rules and cleanup checks must evaluate whole chains rather than expiring individual files by age alone.

## 8. Verifiable security requirement set

### 8.1. Structure of a requirement

A good requirement names subject, data scope, mandatory behavior, error conditions, and proof:

> When **[subject or job]** performs **[operation]** on **[copy tier]**, the system must **[observable behavior]**. If **[conditions are missing or errors occur]**, the system must **[safe behavior]**. Verified by **[test cases or evidence]**.

Weak requirement: “Backups must be secure and recover quickly.”

More specific requirement: “Production application identities must not read, delete, modify permissions on, or change retention of the backup store; attempted operations by these identities must be denied and emit appropriate audit events.”

### 8.2. Illustrative requirements for the order service

| ID | Requirement statement | Acceptance criteria and evidence |
|---|---|---|
| REQ-BKP-01 | Backup scope catalog must cover order data, logs needed for recovery, referenced files, catalogs, and identified dependencies. | Reconcile against asset inventory and restore one business flow with complete data, files, and configs. |
| REQ-BKP-02 | Backups and temporary data must be protected in transit and at rest via accepted mechanisms; out-of-scope actors cannot decrypt. | Config evidence, negative access tests, and inspection of temp-file creation, download, and restore paths. |
| REQ-BKP-03 | Production apps and admins cannot administer the independent recovery tier; backup creation jobs cannot self-delete protected copies. | Test read, delete, permission change, and retention shortening across every listed identity. |
| REQ-BKP-04 | Tamper-resistant copy tier must enforce a 30-day protection window in this example, with non-bypassable lock restrictions for defined privileges. | Test on trial copies: modify, delete, lifecycle change, and duration reduction behave per policy. |
| REQ-BKP-05 | Region-loss scenario for order data must meet RPO <= 15 minutes and RTO <= 4 hours per defined measurement anchors. | Drill record logging disruption time, actual data point, time business flow passed, and environment conditions. |
| REQ-BKP-06 | Copies qualify for use only when all chain parts are present, integrity verification passes, and consistent recovery is available. | Simulate missing log or altered byte in trial copy; system detects and refuses marking point recoverable. |
| REQ-BKP-07 | When production region is unreachable, authorized recovery operators can obtain copies, catalogs, and decryption capability via approved path. | Drill blocking primary region; rely on no accounts, keys, or docs existing only in that region. |
| REQ-BKP-08 | Changes to permissions, schedules, retention, key state, and restore outcomes are audited; high-risk events alert on-call staff. | Run a policy edit and a denied action; verify alert content, timing, and recipients. |
| REQ-BKP-09 | Test restores containing real data run only in approved protection zones without sending real emails, SMS, or transactions. | Inspect zone access rights, outbound network controls, integration configs, and post-drill cleanup. |
| REQ-BKP-10 | Before reopening service post-restore, apply current permissions, handle potentially compromised credentials, and verify tenant isolation. | Test revoked permissions, old sessions, locked accounts, cross-tenant actions, and post-restore audits. |
| REQ-BKP-11 | Backup disposal follows retention policy and recovery chain dependencies; never delete locked copies or still-needed decryption keys. | Evidence of expiration math, chain dependencies, and pre-delete checks; test boundary timestamps. |
| REQ-BKP-12 | When backups fail or recovery-point age exceeds thresholds, alert and do not display compliant status. | Inject faults, pause log shipping, or fill test storage; dashboards and alerts accurately show non-compliance. |

Some requirements combine several checks because they describe a unified property. When breaking them into backlog items, preserve links to the objective and never drop error cases.

### 8.3. Separate operational thresholds from recovery targets

For example, targeting a 15-minute RPO, operations sets an alert when the newest eligible recovery point ages past 10 minutes and escalates to an incident past 15 minutes. Specify clearly:

- “Age” counts from the data point itself, not when a backup file finished uploading.
- Time sources and clock-skew handling must be trustworthy enough for measurement.
- Detection and alert-routing times are measured; e.g., deliver to on-call within 5 minutes of monitor detection.
- Early alerts do not guarantee RPO will never be breached; they create room to intervene before missing the target.

If information is insufficient to determine the recovery point, status must read unverified or non-compliant rather than defaulting green.

## 9. Designing a safe recovery workflow

### 9.1. Stages need transition conditions

```text
Choose scenario and scope
        -> Identify trusted recovery point
        -> Prepare isolated recovery zone
        -> Retrieve copies, keys, and dependencies
        -> Verify integrity, versions, and usability
        -> Restore and reconcile consistency
        -> Apply current security state
        -> Run business and authorization tests
        -> Approve service reopening, monitor post-recovery
```

This is a guiding sequence to adapt by technology and scenario. For instance, ransomware response also requires investigation coordination, isolating affected systems, and preserving forensic evidence before reconnecting.

### 9.2. Restore destinations are security boundaries

Data restore permissions must bind to approved destinations. If someone can pull a production backup and restore it onto a personal laptop, source authorization no longer protects that data.

Restore destinations need restricted access, storage encryption, network controls, and suitable observability. Never let a test environment emit notifications or hit real integrations just because copied queues and old configs came along.

With multi-tenant backups, single-tenant restore requirements must specify how to avoid exposing other tenants. Tooling may need a full restore inside a privileged zone followed by controlled extraction; never hand the entire copy to someone authorized for only one tenant.

### 9.3. Restoring data does not mean restoring old permissions

Last week's snapshot may hold accounts locked today, revoked permissions, rotated passwords or tokens, and unpatched configs.

Before reopening service, identify current-state sources and reconciliation procedures:

- Reapply locked accounts and revoked permissions.
- Rotate or revoke potentially compromised credentials; never resurrect old sessions.
- Bring configs and required patches to an accepted state.
- Verify tenant isolation, masking, and auditing on restored flows.
- Handle data changes committed after backup time per approved procedure.

Do not apply key revocation mechanically: keys needed to decrypt old backups must be kept or transitioned per plan, whereas access credentials may require immediate rotation. Distinguish those two lifecycles.

### 9.4. Conditions to reopen service

In the sample system, reopen only when mandatory integrity and reconciliation checks pass, essential business flows work, current permissions are applied, and accountable owners accept the outcome.

If exceptions exist, document opened feature scope, unrecovered data, impact, temporary mitigations, and risk accepter. Never relabel an incomplete restore as “full success.”

## 10. Testing backups via restores and fault injection

### 10.1. Three complementary verification levels

1. **Job monitoring:** detect missed schedules, transfer failures, low capacity, or lagging logs.
2. **Copy verification:** inspect components, integrity, versions, and dependencies of recovery points.
3. **Service recovery drills:** restore into controlled environments, run business and permission tests, and measure actual timings.

Earlier levels support later ones without replacing them. A readable file does not prove data consistency; a booting database does not prove service readiness.

### 10.2. Test case matrix

| Test case | Action | Expected result |
|---|---|---|
| TC-BKP-01 | Use app identity to try reading, deleting, or altering retention | Denied per permission matrix; appropriate audit logged |
| TC-BKP-02 | Use production admin to target independent copy tier | Cannot destroy copies within defined protection scope |
| TC-BKP-03 | Try editing, deleting, or shortening retention on locked trial copy | Matches lock semantics; special-privilege exceptions identified and handled |
| TC-BKP-04 | Sever path to primary region and execute recovery | Approved alternate access, catalog, and keys succeed |
| TC-BKP-05 | Drop a chain piece or alter a byte in trial copy | Verification catches error; faulty point never marked valid |
| TC-BKP-06 | Restore copy encrypted with old key version post-rotation | Decrypts per permissions and procedure, or clearly detects missing dependency |
| TC-BKP-07 | Delay transaction logs in test environment | Recovery point evaluated as older; alerts fire at right thresholds |
| TC-BKP-08 | Restore orders and files at a chosen point | Does not ignore missing references; data and business reconciliation passes |
| TC-BKP-09 | Restore data containing revoked accounts or permissions | Current permissions applied before reopening service |
| TC-BKP-10 | Restore a single tenant from multi-tenant backup | Zero cross-tenant data provided to recipient |
| TC-BKP-11 | Run jobs with email, queues, and integrations inside restore zone | Zero impact on real users or external endpoints |
| TC-BKP-12 | Fill capacity or induce job failures | Never silently purges protected copies; alerts and status stay accurate |
| TC-BKP-13 | Evaluate expiration at boundaries and across incremental chains | Never deletes still-needed chain links or copies under active holds |
| TC-BKP-14 | End drill | Temp data handled per deadline; evidence omits unneeded payloads |

Tests modifying or corrupting data must use trial copies and authorized environments. Never corrupt the last valid backup protecting a live system to test a requirement.

### 10.3. Given–When–Then acceptance criteria

```gherkin
Scenario: Production lost yet orders recover within targets
  Given production is unreachable starting at t0
    And eligible backup points and log chains exist for recovery
    And emergency access credentials are managed outside the lost region
  When recovery team executes approved procedure in isolated zone
  Then order data recovers to verified point tr
    And t0 minus tr does not exceed scenario RPO
    And service meets business and security criteria before RTO deadline
    And no dependency existing solely in the lost production region is required
    And no real transactions or notifications occur during testing
```

This scenario tests infrastructure loss under stated assumptions. It does not prove point `tr` is trustworthy in a prolonged intrusion; that case requires separate clean-point selection criteria.

### 10.4. Drill schedules and evidence

An illustrative schedule might include automated post-job checks, monthly representative restores, and quarterly region-loss drills. Adjust by criticality, change velocity, and execution time rather than treating illustrative frequencies as universal norms.

Changing storage technology, backup formats, database versions, key models, identity systems, or admin privileges are triggers to re-run relevant verification before relying on the new design.

Drill reports should document scenario, assumptions, system versions, copy IDs, data point, stage durations, reconciliation results, permission checks, and limitations. Restoring a small subset does not extrapolate linearly to full dataset timings; document scale and test conditions explicitly.

## 11. Retention, disposal, and restored data

### 11.1. Choose retention by purpose

Retention must balance recovery needs, late-incident detection, defined preservation obligations, cost, and risks of keeping data longer. Older copies widen the recovery window while extending how long data and keys require protection.

For each copy tier, record creation schedule, retention period, lock duration, tier transitions, and retention exceptions. Never let a default lifecycle rule purge still-needed chain links, nor keep backups forever merely because no owner was assigned.

Legal or contractual storage location and retention rules must be determined from the organization's actual context. Never turn illustrative lesson numbers into universal mandates.

### 11.2. Handling deletion requests with immutable backups

If source-deleted data remains inside non-modifiable backups, policy must clearly explain which copies retain it, who can access them, when they expire, and what happens if restoring from them.

One design pattern maintains a protected change ledger or reconciliation store to reapply deletions, deactivations, or usage limits post-restore. That ledger itself can hold sensitive identifiers and needs dedicated permissions, retention, and recovery paths.

Never claim deleting a live record immediately removes all backup copies. Equally, never ignore data-disposal obligations merely because immutability is enabled. Clarify applicable policies and obligations before choosing lock durations.

### 11.3. Key destruction is not routine cleanup

Destroying keys can render a copy set undecryptable. Before using this to dispose of data, know which copies share the key, whether copies or wrapped keys exist elsewhere, and whether the mechanism truly prevents access under the stated objective.

Never treat deleting a key alias as proof all data is disposed of. Prove scope, dependencies, and outcomes for the actual mechanism used.

## 12. Logging, monitoring, and response

Key events include schedule, permission, retention, and key-state edits, copy creation and deletion, verification failures, restore start and completion, emergency-privilege use, and data-download access.

Illustrative audit design for a restore operation:

```json
{
  "event": "backup_restore_requested",
  "actorRef": "recovery-operator-test-03",
  "backupRef": "backup-test-2026-11-27-a",
  "scopeRef": "orders-test",
  "targetRef": "isolated-recovery-test",
  "approvalRef": "approval-test-21",
  "policyVersion": "backup-policy-v4",
  "decision": "allowed",
  "correlationId": "recovery-test-18"
}
```

Never log passwords, decryption keys, credentialed URLs, or business records into audits. Even references can be sensitive and require restricted access and retention.

Alert when jobs are disabled, recovery-point age breaches thresholds, protection durations shrink, keys are scheduled for destruction, abnormal downloads occur, or verification repeatedly fails. Monitoring channels and response docs must remain available if production goes down; otherwise teams lose both data and visibility.

When compromise indicators appear, also assess data exfiltration. Successfully restoring a system does not fix confidentiality loss from backups read without authorization.

## 13. Traceability from risks to evidence

| Risk | Related requirements | Architectural decisions | Key evidence | Example owners |
|---|---|---|---|---|
| R-BKP-01, R-BKP-02 | REQ-BKP-03, REQ-BKP-04 | Separate identities, independent copy tier, retention locks | TC-BKP-01 through TC-BKP-03 | Platform team, information security |
| R-BKP-03 | REQ-BKP-02, REQ-BKP-09 | Encryption, key management, download limits, target zones | Permission matrix, negative tests, TC-BKP-11 | Data owners, platform team |
| R-BKP-04 | REQ-BKP-01, REQ-BKP-05, REQ-BKP-06 | Catalogs, recovery chains, application reconciliation | TC-BKP-05, TC-BKP-08, RPO/RTO measurements | Data team, application team |
| R-BKP-05 | REQ-BKP-07 | Dependency recovery paths outside failure domain | TC-BKP-04, TC-BKP-06 | Platform team, key management |
| R-BKP-07 | REQ-BKP-10 | Pre-open security-state verification | TC-BKP-09, TC-BKP-10 | Identity team, application team |
| R-BKP-08 | REQ-BKP-09, REQ-BKP-11 | Controlled test zones, expirations, cleanup | TC-BKP-14, lifecycle reports | Operations team |

Every requirement needs an owner and verification status. When evidence fails or assumptions shift, update risk assessments and remediation plans rather than merely tweaking dashboards green.

## 14. Practice exercise

An order service has a database, object storage, and nightly jobs. Snapshots sit in the same account as production. Decryption keys are accessible only via the identity system in the primary region. Dashboards report green, yet no restore test has run in six months. Developers can download copies to investigate bugs.

Write a backup protection specification for this system:

1. Identify at least five risks and point out dependencies that could fail simultaneously.
2. Classify data, define copy scope, and specify who may perform each operation.
3. Propose scenario-specific RPO, RTO, and retention targets, explaining business impact.
4. Write at least six numbered requirements with error conditions and acceptance criteria.
5. Design drills for production loss, missing keys, broken log chains, and restoring revoked permissions.
6. Specify restore-zone protection, temporary data controls, and handling deleted data on restore.
7. Identify residual limits, especially the possibility that copies already hold corrupted data or compromised state.

A complete design proves both protection of copies and ability to use copies to return the service to an accepted state. That turns recovery goals into security requirements that can be implemented, measured, and maintained across the development lifecycle.
